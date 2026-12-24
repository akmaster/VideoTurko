"""Photos of the library records from several angles, and characters in a chosen outfit.

Two ways:
  hizli  Z-Image-Turbo. People and animals are drawn side by side in one wide picture, so the face is the same in
         all of them; the picture is then cut at the empty gaps. The model does not always draw every angle.
         Other pages get one picture per angle from the same description.
  koru   the first angle with Z-Image-Turbo (or the user's own photo), then every other angle with
         Qwen-Image-Edit 2511, which looks at the first one. Slow, but the face and the parts stay the same.

Pictures are written to girdi/kutuphane/<record>/ and never overwritten. Each finished angle is stored in the
record at once; the angles that are left stay in the record's "cekim", so a stopped job can go on later.
"""

import random
import re
import subprocess
import time

from studio.sunucu import kutuphane_alan as alan
from studio.sunucu.kutuphane_uyum import KISA_UST
from studio.sunucu.kutuphane_is import Is, IsHatasi

srv = None  # bound by studio/server.py at import time

DIKEY, YATAY, KARE = (768, 1024), (1344, 768), (1024, 1024)
TOPLU = (2048, 1024)
QWEN_SINIRI_SN = 1500           # one angle took 270 s on an RTX 3070 Ti; slower cards need more
ZIMAGE_SINIRI_SN = 600
FON = "plain light grey seamless studio background, soft even light, sharp focus, realistic photograph"
ANA_ACI = {"karakter": "onden", "kiyafet": "onden", "mekan": "genel", "nesne": "onden", "stil": "ornek"}
ACI_EN = {
    "karakter": {
        "onden": "front view from the waist up, looking straight into the camera", "capraz": "three-quarter view from the waist up, head and body turned 45 degrees to the side",
        "yandan": "exact side profile from the waist up, facing left", "arkadan": "seen from behind from the waist up, back of the head visible, face not visible",
        "tamboy": "full body standing, front view, from head to shoes, whole figure inside the frame"},
    "hayvan": {
        "onden": "front view, head and chest, looking into the camera", "capraz": "three-quarter view of the head and chest", "yandan": "exact side view of the whole body, facing left",
        "arkadan": "seen from behind, whole body, tail visible", "tamboy": "whole body standing, slightly from the front, from ears to paws inside the frame"},
    "kiyafet": {"onden": "front view of the whole outfit", "arkadan": "back view of the whole outfit", "kumas": "extreme close-up of the main fabric, weave and stitching visible"},
    "mekan": {"genel": "wide establishing shot of the whole place", "karsi": "the same place seen from the opposite side, reverse angle", "ayrinti": "close detail shot of the most striking object in the place",
              "gece": "the same wide view at night, with night lighting"},
    "nesne": {"onden": "front view, the whole object from end to end inside the frame, empty space around it", "yandan": "exact side view, the whole object", "arkadan": "back view, the whole object", "yakin": "close-up of its most distinctive detail"},
    "stil": {"ornek": "one still frame, wide shot of a person walking along a street by the sea, seen from a distance, head and face visible, open sky above the head"},
}
# Order of the angles in a wide picture, left to right, as the trials on the real card showed: when views are missing it is
# the back first, then the three-quarter view. YAKIN: only the head-and-shoulder figures, next to a full-body one.
YAKIN = {0: [], 1: ["onden"], 2: ["onden", "yandan"], 3: ["onden", "capraz", "yandan"], 4: ["onden", "capraz", "yandan", "arkadan"]}
SIRALI = {1: ["onden"], 2: ["onden", "tamboy"], 3: ["onden", "yandan", "tamboy"], 4: ["onden", "capraz", "yandan", "tamboy"], 5: ["onden", "capraz", "yandan", "arkadan", "tamboy"]}


def olanaklar() -> dict:
    """What the installed models allow; the page shows only that."""
    return {"hizli": bool(srv.check_z_image_ready()), "koru": bool(srv.check_qwen_edit_2511_ready())}


# ---------------------------------------------------------------------------
# Prompts
# ---------------------------------------------------------------------------
def _grup(koleksiyon: str, k: dict) -> str:
    return "hayvan" if koleksiyon == "karakter" and (k.get("agac") or {}).get("tur") == "Hayvan" else koleksiyon


def _giyinik(koleksiyon: str, k: dict) -> str:
    """People are always dressed, whatever the fields say."""
    if _grup(koleksiyon, k) != "karakter":
        return ""
    genc = (k.get("agac") or {}).get("yas_grubu") in ("Bebek", "Çocuk", "Ergen")
    return ", fully clothed in ordinary modest age-appropriate clothes" if genc else ", fully clothed"


def _kumas_istemi(k: dict) -> str:
    """Only the cloth. Seen on the real card: with the whole outfit in the text a mannequin was pasted onto the close-up."""
    alanlar = {a: d for a, d in (k.get("alanlar") or {}).items() if a in ("ust_parca", "kumas", "doku", "desen", "ana_renk")}
    metin = srv.kutuphane.tarif("kiyafet", k if k.get("tarif_el") else {**k, "alanlar": alanlar}, "foto", 400)
    if not k.get("tarif_el"):
        metin = ", ".join(metin.split(", ")[1:]) or metin       # without "a summer casual outfit for a woman"
    return (f"Extreme close-up macro photograph of cloth: {metin}. One piece of fabric fills the whole picture from edge to edge, weave and stitching visible, "
            "soft even light, sharp focus, realistic photograph")


def istem(koleksiyon: str, k: dict, aci: str, referansli: bool, giysi_ayni: bool = True) -> str:
    """giysi_ayni=False: the character has another outfit chosen than the one in the reference photo."""
    grup = _grup(koleksiyon, k)
    if aci == "kumas":
        return f"{_kumas_istemi(k)}{'. The same fabric, colour and pattern as the clothes in the reference image' if referansli else ''}"
    # The night view and the reverse view must not repeat the hour of the main view
    metin = srv.kutuphane.tarif(koleksiyon, k, {"gece": "gece", "karsi": "karsi", "ayrinti": "karsi"}.get(aci, "foto_ust" if grup == "karakter" and aci != "tamboy" else "foto"), 700 if referansli else 1500)
    ne = {"karakter": "person", "hayvan": "animal", "kiyafet": "outfit", "mekan": "place", "nesne": "object"}.get(grup, "")
    bakis = ACI_EN[grup][aci]
    if referansli:
        ayni = {"karakter": "face, age, hair, skin and clothes" if giysi_ayni else "face, age, hair and skin", "hayvan": "coat, colours, markings and proportions", "kiyafet": "garments, colours and fabric",
                "mekan": "architecture, furniture, materials and colours", "nesne": "shape, parts, material, colours and marks"}[grup]
        arka = "" if grup == "mekan" else f" {FON}."
        return f"Show the same {ne} from the reference image: {bakis}. Keep the {ayni} exactly the same.{arka} {metin}{_giyinik(koleksiyon, k)}"
    if grup == "mekan":
        if aci in ("karsi", "ayrinti"):
            # On the real card "from the stands to the pitch" gave the main view three times
            metin = metin.replace(", seen from the stands", "")
            nesne = (k.get("alanlar") or {}).get("one_cikan")
            if aci == "ayrinti" and nesne and nesne != "Yok" and not k.get("tarif_el"):
                bakis = f"close-up of {alan._ceviri(k.get('ceviri'), 'one_cikan', nesne) or nesne}, filling most of the frame, shallow depth of field"
            elif aci == "karsi" and "stadium" in metin:
                bakis = "low view from the grass of the pitch, looking up at the stands full of spectators"
        return f"{bakis}, {metin}, no text, edge-to-edge picture without a border or frame, realistic photograph"
    if grup == "stil":
        # A dark detective film was drawn at noon by the sea: the sample scene follows the style
        if re.search(r"suspenseful|mysterious|low-key|deep black shadows|\bnight", metin) and not re.search(r"golden hour|high-key|natural light", metin):
            bakis = "one still frame, wide shot of a person in a long coat and hat standing in an empty city street at night, seen from a distance in the middle of the picture, head and face visible, a lit street lamp and dark buildings rising above the head"
        return f"{bakis}, {metin}, no text"
    if grup == "kiyafet":
        return f"{bakis}, {metin}, displayed on one headless shop mannequin, a single figure in the middle, no person, {FON}"
    return f"{'Portrait photograph' if grup == 'karakter' else 'Photograph'} of {metin}{_giyinik(koleksiyon, k)}, {bakis}, single {ne}{", natural human body proportions, normal head size" if grup == "karakter" else ""}, {FON}"


def toplu_istem(koleksiyon: str, k: dict) -> str:
    grup = _grup(koleksiyon, k)
    ne = "person" if grup == "karakter" else "animal"
    return (f"Casting reference sheet, one wide photograph on a {FON}. The same {ne} is shown five times next to each other in one row, with wide empty grey space between the figures. "
            f"From left to right: 1) {ACI_EN[grup]['onden']}; 2) {ACI_EN[grup]['capraz']}; 3) {ACI_EN[grup]['yandan']}; 4) {ACI_EN[grup]['arkadan']}; 5) {ACI_EN[grup]['tamboy']}. "
            f"Identical face, hair and clothes in all five. No text, no lines, no frames. The {ne}: {srv.kutuphane.tarif(koleksiyon, k, 'foto', 1300)}{_giyinik(koleksiyon, k)}")


# ---------------------------------------------------------------------------
# Cutting the wide picture
# ---------------------------------------------------------------------------
def figurleri_bul(gri: bytes, en: int, boy: int) -> list[tuple[int, int, int]]:
    """(start, end, head width) of each figure in a small grey picture with an even background, left to right.

    Only the upper part is looked at: shoulders and sleeves of neighbours often touch, heads do not.
    """
    ust = sorted(gri[:en * max(2, boy // 32)])
    fon = ust[len(ust) // 2]

    def dolu(bas: float, son: float, oran: float) -> list[bool]:
        satirlar = range(int(boy * bas), int(boy * son))
        return [sum(abs(gri[y * en + x] - fon) > 22 for y in satirlar) > len(satirlar) * oran for x in range(en)]

    genel, kafa, araliklar, bas = dolu(0.04, 0.44, 0.05), dolu(0.14, 0.22, 0.3), [], None
    for x, d in enumerate([*genel, False]):
        if d and bas is None:
            bas = x
        elif not d and bas is not None:
            if x - bas >= en * 0.05:
                araliklar.append((bas, x, sum(kafa[bas:x])))
            bas = None
    return araliklar


def acilari_adlandir(araliklar: list[tuple[int, int, int]], grup: str = "karakter") -> list[str | None]:
    """The angle of each figure. A full-body figure has a much smaller head; a second one is left out."""
    if not 1 <= len(araliklar) <= 6:
        return [None] * len(araliklar)
    if grup == "hayvan":            # animals always come whole and sitting: size tells nothing; with four, the side view was missing
        return {**SIRALI, 4: ["onden", "capraz", "arkadan", "tamboy"]}.get(len(araliklar), [None] * len(araliklar))
    en_buyuk = max(k for _, _, k in araliklar)
    tam = [k < en_buyuk * 0.65 for _, _, k in araliklar]
    if not any(tam):
        return SIRALI.get(len(araliklar), [None] * len(araliklar))
    yakin, sonuc, tam_var = iter(YAKIN[min(tam.count(False), 4)]), [], False
    for t in tam:
        sonuc.append(("tamboy" if not tam_var else None) if t else next(yakin, None))
        tam_var = tam_var or t
    return sonuc


def _ffmpeg(*arg: str) -> bytes:
    ffmpeg = srv.find_ffmpeg()
    if not ffmpeg:
        raise IsHatasi("FFmpeg bulunamadı. Fotoğrafı açılara ayırmak için gerekir.")
    r = subprocess.run([str(ffmpeg), "-v", "error", "-y", *arg], stdin=subprocess.DEVNULL, capture_output=True, timeout=60, creationflags=srv.series_routes.CF)
    if r.returncode:
        print(f"Toplu fotoğraf ayrılamadı: {r.stderr.decode('utf-8', 'replace')[-300:]}", flush=True)
        raise IsHatasi("Fotoğraf açılara ayrılamadı. Yeniden deneyin.")
    return r.stdout


def kesim_yerleri(gri: bytes, en: int, satir: int, araliklar: list[tuple[int, int, int]]) -> list[tuple[int, int]]:
    """(left, right) of each figure: cut at the emptiest column between two heads, then the empty sides are trimmed."""
    ust = sorted(gri[:en * 8])
    fon = ust[len(ust) // 2]
    dolu = [sum(abs(gri[y * en + x] - fon) > 22 for y in range(satir)) for x in range(en)]
    sinir = [0]
    for (_, b, _), (a, _, _) in zip(araliklar, araliklar[1:]):
        en_az = min(dolu[b:a + 1])
        bos = [x for x in range(b, a + 1) if dolu[x] == en_az]
        sinir.append(bos[len(bos) // 2])
    sinir.append(en)
    sonuc, pay = [], int(en * 0.03)
    for sol, sag, (a, b, _) in zip(sinir, sinir[1:], araliklar):
        esik = satir * 0.02
        ilk = next((x for x in range(sol, a + 1) if dolu[x] > esik), a)
        son = next((x for x in range(sag - 1, b - 2, -1) if dolu[x] > esik), b - 1)
        sonuc.append((max(sol, ilk - pay), min(sag, son + 1 + pay)))
    return sonuc


def ayir(toplu, klasor, damga: str, grup: str = "karakter") -> dict:
    """Cuts the wide picture into one file per figure: {angle: path}. Empty when the figures touch each other."""
    en, boy = 512, 256
    gri = _ffmpeg("-i", str(toplu), "-vf", f"scale={en}:{boy}", "-pix_fmt", "gray", "-f", "rawvideo", "-")
    araliklar = figurleri_bul(gri, en, boy)
    if not araliklar or any(b - a > en * 0.45 for a, b, _ in araliklar):
        return {}
    # Next to a full-body person the others are head-and-shoulder views: below the chest they are cut off or covered
    yakin = grup == "karakter" and min(k for _, _, k in araliklar) < max(k for _, _, k in araliklar) * 0.65
    oran, sonuc = TOPLU[0] / en, {}
    for (sol, sag), aci in zip(kesim_yerleri(gri, en, int(boy * 0.54) if yakin else boy, araliklar), acilari_adlandir(araliklar, grup)):
        if not aci:
            continue
        hedef = klasor / f"{aci}_{damga}.png"
        yukseklik = int(TOPLU[1] * 0.54) if yakin and aci != "tamboy" else TOPLU[1]
        _ffmpeg("-i", str(toplu), "-vf", f"crop={int((sag - sol) * oran) // 2 * 2}:{yukseklik}:{int(sol * oran)}:0", "-frames:v", "1", str(hedef))
        sonuc[aci] = hedef
    return sonuc


# ---------------------------------------------------------------------------
# Rendering
# ---------------------------------------------------------------------------
def _boyut(koleksiyon: str, aci: str, grup: str) -> tuple[int, int]:
    if koleksiyon in ("mekan", "stil"):
        return YATAY
    if koleksiyon == "nesne" or aci == "kumas" or (grup == "hayvan" and aci in ("yandan", "tamboy", "arkadan")):
        return KARE
    return DIKEY


def _ciz(is_: Is, metin: str, hedef, boyut: tuple[int, int], tohum: int, refler=None) -> None:
    is_.durdu_mu()
    ok, hata = srv.series_routes._render_still_image(
        metin, hedef, *boyut, "qwen_edit_2511" if refler else "z_image_turbo", srv, ref_images=refler, tohum=tohum,
        sure_siniri=QWEN_SINIRI_SN if refler else ZIMAGE_SINIRI_SN)
    is_.durdu_mu()
    if not ok:
        print(f"Karakter sayfası fotoğrafı çekilemedi: {hata}", flush=True)
        if re.search(r"out of memory|allocate", str(hata), re.I):
            raise IsHatasi("Ekran kartı belleği (VRAM) yetmedi. Kartı kullanan diğer programları kapatıp yeniden deneyin.")
        raise IsHatasi("Çekim zaman sınırını aştı. Yeniden deneyin." if hata == "Zaman aşımı" else "Fotoğraf çekilemedi. Yeniden deneyin.")


def _klasor(koleksiyon: str, k: dict):
    d = srv.GIRDI_DIR / "kutuphane" / re.sub(r"[^\w-]+", "_", f"{koleksiyon}_{k['id']}", flags=re.ASCII)[:80]
    d.mkdir(parents=True, exist_ok=True)
    return d


def _goreli(dosya) -> str:
    return f"girdi/{dosya.resolve().relative_to(srv.GIRDI_DIR.resolve()).as_posix()}"


def _dosyasi(yol: str):
    dosya = srv.resolve_media_path(yol, [srv.GIRDI_DIR, srv.RUNS_DIR]) if yol else None
    return dosya if dosya and dosya.is_file() else None


def cek(is_: Is, koleksiyon: str, kimlik: str, yol: str, acilar: list[str]) -> dict:
    """Shoots the angles. The front view comes first because the others look at it."""
    kutuphane, adlar, ana = srv.kutuphane, srv.kutuphane.ACILAR[koleksiyon], ANA_ACI[koleksiyon]
    k = srv.kutuphane_doldur.kaydi_cevir(is_, koleksiyon, kimlik)
    kalan = [a for a in adlar if a in acilar]
    tohum, damga, klasor = random.randrange(1, 2**31), time.strftime("%Y%m%d_%H%M%S"), _klasor(koleksiyon, k)
    kutuphane.degistir(koleksiyon, kimlik, lambda x: x.update(cekim={"yol": yol, "bekleyen": kalan}))
    srv.clean_system_memory()

    if yol == "hizli" and koleksiyon == "karakter" and len(kalan) > 1:
        ayrilan = {}
        for deneme in range(2):
            is_.adim("Toplu fotoğraf çekiliyor" if not deneme else "Açılar iç içe çıktı, yeniden çekiliyor", 0)
            toplu = klasor / f"toplu_{damga}_{deneme + 1}.png"
            _ciz(is_, toplu_istem(koleksiyon, k), toplu, TOPLU, tohum + deneme)
            ayrilan = ayir(toplu, klasor, f"{damga}_{deneme + 1}", _grup(koleksiyon, k))
            if len(ayrilan) >= 3:
                break
        if not ayrilan:
            raise IsHatasi("Açılar tek karede iç içe çıktı. Yeniden deneyin ya da Yüzü koru yolunu seçin.")
        for aci, dosya in ayrilan.items():
            if aci in kalan:
                kutuphane.foto_yaz(koleksiyon, kimlik, aci, _goreli(dosya))
        is_.biten = len(ayrilan)
        return {"kayit": kutuphane.gorunum(koleksiyon, kutuphane.bul(koleksiyon, kimlik))}

    for i, aci in enumerate(kalan):
        is_.adim(f"{adlar[aci]} çekiliyor", i)
        k = kutuphane.bul(koleksiyon, kimlik)
        ref, giyimli = None, None
        if aci != ana and yol == "koru":        # the photo in the chosen outfit has the same face and the right clothes
            giyimli = koleksiyon == "karakter" and _dosyasi(kutuphane.giydirme_fotosu(k)) or None
            ref = giyimli or _dosyasi(kutuphane.fotolar(koleksiyon, k).get(ana, ""))
        giysi_ayni = bool(giyimli) or koleksiyon != "karakter" or not kutuphane.giyili(k)
        hedef = klasor / f"{aci}_{damga}.png"
        _ciz(is_, istem(koleksiyon, k, aci, bool(ref), giysi_ayni), hedef, _boyut(koleksiyon, aci, _grup(koleksiyon, k)), tohum, [ref] if ref else None)
        kutuphane.foto_yaz(koleksiyon, kimlik, aci, _goreli(hedef))
    is_.biten = len(kalan)
    return {"kayit": kutuphane.gorunum(koleksiyon, kutuphane.bul(koleksiyon, kimlik))}


def baslat(body: dict) -> Is:
    kutuphane = srv.kutuphane
    koleksiyon = kutuphane.koleksiyon_oku(body.get("koleksiyon"))
    k = kutuphane.bul(koleksiyon, body.get("id"))
    adlar, ana = kutuphane.ACILAR[koleksiyon], ANA_ACI[koleksiyon]
    istenen = body.get("acilar") if isinstance(body.get("acilar"), list) else []
    acilar = [a for a in adlar if a in istenen] or list(adlar)
    if not kutuphane.tarif(koleksiyon, k, "foto"):
        raise kutuphane.Hata("Tarif boş. Önce alanları doldurun.")
    yol, var = "koru" if body.get("yol") == "koru" else "hizli", olanaklar()
    ana_foto = _dosyasi(kutuphane.fotolar(koleksiyon, k).get(ana, ""))
    if ana_foto and ana not in acilar and var["koru"]:
        yol = "koru"            # single angles and the user's own photo: only this way keeps the same face
    if yol == "koru" and not ana_foto and ana not in acilar:
        acilar = [a for a in adlar if a == ana or a in acilar]
    if yol == "koru" and (len(acilar) > 1 or ana not in acilar) and not var["koru"]:
        raise kutuphane.Hata("Qwen-Image-Edit 2511 modeli kurulu değil. Hızlı yolu seçin.")
    if (yol == "hizli" or ana in acilar) and not var["hizli"]:
        raise kutuphane.Hata("Z-Image-Turbo modeli kurulu değil. scripts/indir_z_image.py ile indirebilirsiniz.")
    is_ = Is("foto", koleksiyon, k["id"], str(k.get("name") or k.get("ad") or ""), len(acilar))
    return srv.kutuphane_is.baslat(is_, lambda i: cek(i, koleksiyon, k["id"], yol, acilar))


# ---------------------------------------------------------------------------
# Dressing
# ---------------------------------------------------------------------------
def giydir(is_: Is, karakter_id: str, kiyafet_id: str) -> dict:
    kutuphane = srv.kutuphane
    kiyafet = srv.kutuphane_doldur.kaydi_cevir(is_, "kiyafet", kiyafet_id)
    k = kutuphane.bul("karakter", karakter_id)
    is_.adim("Kıyafet giydiriliyor", 0)
    f = kutuphane.fotolar("karakter", k)
    kisi = _dosyasi(f.get("onden", "")) or _dosyasi(f.get("tamboy", ""))
    damga, klasor = time.strftime("%Y%m%d_%H%M%S"), _klasor("karakter", k)
    hedef = klasor / f"giyim_{damga}.png"
    # Only the front view: the back view or the fabric close-up as reference would give wrong clothes, the text alone is better
    refler, giysi = [kisi], _dosyasi(kutuphane.fotolar("kiyafet", kiyafet).get("onden", ""))
    genc = _giyinik("karakter", k).endswith("age-appropriate clothes")
    if giysi and not (genc and KISA_UST.search(kutuphane.tarif("kiyafet", kiyafet, "foto", 700))):       # no cropped top on a minor
        # Seen on the real card: with the whole mannequin as reference the model copies its pose from far away and
        # loses the face. Only the upper part goes in.
        ust = klasor / f"kiyafet_ust_{damga}.png"
        _ffmpeg("-i", str(giysi), "-vf", "crop=iw:ih*0.56:0:ih*0.06", "-frames:v", "1", str(ust))
        refler.append(ust)
    t = alan.agac_en("karakter", k.get("agac") or {}, k.get("ceviri") or {})
    if _grup("karakter", k) == "hayvan":
        ne = "animal"
    elif t.get("yas_grubu") in ("baby", "child", "teenager"):
        ne = {"female": "girl", "male": "boy"}.get(t.get("cinsiyet"), "child")
    else:
        ne = {"female": "woman", "male": "man"}.get(t.get("cinsiyet"), "person")
    # "an outfit for a man" would change the person
    tarif = re.sub(r" for an? \w+", "", kutuphane.tarif("kiyafet", kiyafet, "foto", 700), count=1)
    if genc:
        tarif = KISA_UST.sub("T-shirt", tarif)
    # Seen on the real card: the white arms, neck and legs of the mannequin came out as a turtleneck and leggings
    # The user's own photo of an outfit may show a person: only the clothes count there
    tasiyan = "a person or a mannequin" if "onden" in (kiyafet.get("kendi") or []) else "a white plastic shop mannequin"
    bel = ", waist" if KISA_UST.search(tarif) else ""
    manken = "" if len(refler) < 2 else (
        f"Image 2 shows the clothes on {tasiyan}. Take only the clothes from image 2, never the face, hair, skin or white surface of what wears them. "
        + (f"Wherever the described clothes end, the fur of the {ne} in image 1 is visible. " if ne == "animal" else
           f"Wherever the described clothes end, the neck{bel}, arms, hands and legs are the natural skin of the {ne} in image 1, in the same skin tone as the face. "))
    metin = (f"Change only the clothes of the {ne} in image 1{' to the clothes shown in image 2' if len(refler) > 1 else ''}: {tarif}. {manken}"
             f"It is the same {ne}: keep the face, hair, age, skin, body, pose and camera distance of image 1 exactly the same. {FON}{_giyinik('karakter', k)}")
    srv.clean_system_memory()
    _ciz(is_, metin, hedef, DIKEY, random.randrange(1, 2**31), refler)

    def _yaz(x):
        x["giydirmeler"] = [d for d in x.get("giydirmeler") or [] if d.get("kiyafet_id") != kiyafet_id] + [
            {"kiyafet_id": kiyafet_id, "ad": kiyafet.get("ad") or "", "yol": _goreli(hedef), "tarih": time.strftime("%Y-%m-%dT%H:%M:%S")}]
        x["giyili"] = kiyafet_id
    return {"kayit": kutuphane.gorunum("karakter", kutuphane.degistir("karakter", karakter_id, _yaz))}


def giydir_baslat(body: dict) -> Is:
    kutuphane = srv.kutuphane
    k, kiyafet = kutuphane.bul("karakter", body.get("karakter_id")), kutuphane.bul("kiyafet", body.get("kiyafet_id"))
    if not olanaklar()["koru"]:
        raise kutuphane.Hata("Kıyafet giydirmek için Qwen-Image-Edit 2511 modeli gerekir.")
    if not (_dosyasi(kutuphane.fotolar("karakter", k).get("onden", "")) or _dosyasi(kutuphane.fotolar("karakter", k).get("tamboy", ""))):
        raise kutuphane.Hata("Karakterin önden fotoğrafı yok. Önce Karakter sekmesinde fotoğraf çekin.")
    if not kutuphane.tarif("kiyafet", kiyafet, "foto"):
        raise kutuphane.Hata("Kıyafetin tarifi boş. Önce alanları doldurun.")
    is_ = Is("giydir", "karakter", k["id"], str(k.get("name") or ""), 1)
    return srv.kutuphane_is.baslat(is_, lambda i: giydir(i, k["id"], kiyafet["id"]))
