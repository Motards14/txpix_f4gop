"""Mode d'emploi de TxPix F4GOP (PDF), en français et en anglais.

    python docs/manuel/make_manual.py 0.40            -> TxPix_mode_emploi.pdf et TxPix_user_manual_EN.pdf
    python docs/manuel/make_manual.py 0.40 src         (les deux PDF dans src/, joints au programme)

Les captures d'écran sont dans docs/manuel/images (fr_*.jpg, en_*.jpg).
"""
import io
import os
import sys

from PIL import Image as PImage
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.pdfmetrics import registerFontFamily
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (Image, KeepTogether, PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table,
                                TableStyle)
from reportlab.platypus.tableofcontents import TableOfContents

D = os.path.dirname(os.path.abspath(__file__))
IMG = os.path.join(D, "images")
VERSION = sys.argv[1] if len(sys.argv) > 1 else "0.40"
OUTDIR = sys.argv[2] if len(sys.argv) > 2 else D
REPO = "github.com/Motards14/txpix_f4gop"


def _font_dir():
    for d in ("/usr/share/fonts/truetype/dejavu/", os.path.join(D, "fonts"), "C:/Windows/Fonts/"):
        if os.path.exists(os.path.join(d, "DejaVuSans.ttf")):
            return d
    raise SystemExit("Polices DejaVu introuvables (apt install fonts-dejavu-core)")


F = _font_dir()
pdfmetrics.registerFont(TTFont("DV", F + "DejaVuSans.ttf"))
pdfmetrics.registerFont(TTFont("DVB", F + "DejaVuSans-Bold.ttf"))
pdfmetrics.registerFont(TTFont("DVI", F + "DejaVuSans-Oblique.ttf"))
registerFontFamily("DV", normal="DV", bold="DVB", italic="DVI", boldItalic="DVB")

NAVY = colors.HexColor("#141a33")
BLUE = colors.HexColor("#2f6fdc")
PINK = colors.HexColor("#d0308a")
LIGHT = colors.HexColor("#eaf0fb")
GREY = colors.HexColor("#555555")

st = {
    "body": ParagraphStyle("body", fontName="DV", fontSize=10, leading=14.5, spaceAfter=5),
    "cap": ParagraphStyle("cap", fontName="DVI", fontSize=8.5, leading=11, textColor=GREY, alignment=TA_CENTER,
                          spaceAfter=10),
    "h1": ParagraphStyle("h1", fontName="DVB", fontSize=17, leading=21, textColor=NAVY, spaceBefore=4,
                         spaceAfter=8),
    "h2": ParagraphStyle("h2", fontName="DVB", fontSize=12.5, leading=16, textColor=BLUE, spaceBefore=10,
                         spaceAfter=4),
    "bul": ParagraphStyle("bul", fontName="DV", fontSize=10, leading=14, leftIndent=14, bulletIndent=3,
                          spaceAfter=2),
    "num": ParagraphStyle("num", fontName="DV", fontSize=10, leading=14, leftIndent=18, bulletIndent=2,
                          spaceAfter=2),
    "cell": ParagraphStyle("cell", fontName="DV", fontSize=9, leading=12),
    "cellb": ParagraphStyle("cellb", fontName="DVB", fontSize=9, leading=12, textColor=colors.white),
    "tip": ParagraphStyle("tip", fontName="DV", fontSize=9.5, leading=13.5),
}


class Doc(SimpleDocTemplate):
    def afterFlowable(self, f):
        if isinstance(f, Paragraph) and f.style.name in ("h1", "h2"):
            self.notify("TOCEntry", (0 if f.style.name == "h1" else 1, f.getPlainText(), self.page))


def P(t, s="body"):
    return Paragraph(t, st[s])


def B(items):
    return [Paragraph(i, st["bul"], bulletText="•") for i in items]


def N(items):
    return [Paragraph(i, st["num"], bulletText="%d." % k) for k, i in enumerate(items, 1)]


def img(name, width_mm, caption=None, crop=None, raw=False):
    im = PImage.open(os.path.join(IMG, name)).convert("RGB")
    if crop:
        im = im.crop(crop)
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=84, optimize=True)
    buf.seek(0)
    w = width_mm * mm
    h = w * im.height / im.width
    out = [Image(buf, width=w, height=h)]
    if raw:
        return out[0]
    if caption:
        out.append(Paragraph(caption, st["cap"]))
    return KeepTogether(out)


def table(rows, widths):
    data = [[Paragraph(str(c), st["cellb"] if r == 0 else st["cell"]) for c in row] for r, row in enumerate(rows)]
    t = Table(data, colWidths=[w * mm for w in widths], repeatRows=1)
    style = [("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#b9c8e6")), ("VALIGN", (0, 0), (-1, -1), "TOP"),
             ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
             ("BACKGROUND", (0, 0), (-1, 0), BLUE)]
    style += [("BACKGROUND", (0, r), (-1, r), LIGHT) for r in range(2, len(rows), 2)]
    t.setStyle(TableStyle(style))
    return t


def tip(text, title):
    t = Table([[Paragraph("<b>%s :</b> %s" % (title, text), st["tip"])]], colWidths=[170 * mm])
    t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), LIGHT), ("BOX", (0, 0), (-1, -1), 0.8, BLUE),
                           ("LEFTPADDING", (0, 0), (-1, -1), 8), ("RIGHTPADDING", (0, 0), (-1, -1), 8),
                           ("TOPPADDING", (0, 0), (-1, -1), 6), ("BOTTOMPADDING", (0, 0), (-1, -1), 6)]))
    return [Spacer(1, 4), t, Spacer(1, 6)]


def build(lang):
    fr = lang == "fr"
    T = (lambda f, e: f) if fr else (lambda f, e: e)
    K = "fr_" if fr else "en_"
    TIP, IMPORTANT = T("Conseil", "Tip"), T("Important", "Important")
    out = os.path.join(OUTDIR, "TxPix_mode_emploi.pdf" if fr else "TxPix_user_manual_EN.pdf")
    title = T("Mode d'emploi", "User manual")

    def deco(c, doc):
        c.saveState()
        w, h = A4
        c.setStrokeColor(BLUE)
        c.setLineWidth(1.2)
        c.line(20 * mm, h - 14 * mm, w - 20 * mm, h - 14 * mm)
        c.setFont("DV", 8)
        c.setFillColor(GREY)
        c.drawString(20 * mm, h - 12 * mm, "TxPix F4GOP %s — %s" % (VERSION, title.lower()))
        c.drawRightString(w - 20 * mm, 10 * mm, str(doc.page))
        c.drawString(20 * mm, 10 * mm, REPO)
        c.restoreState()

    def cover(c, doc):
        w, h = A4
        c.saveState()
        c.setFillColor(NAVY)
        c.rect(0, h - 125 * mm, w, 125 * mm, fill=1, stroke=0)
        c.setFillColor(PINK)
        c.rect(0, h - 127 * mm, w, 2 * mm, fill=1, stroke=0)
        c.drawImage(os.path.join(IMG, "icone.png"), w / 2 - 30 * mm, h - 90 * mm, 60 * mm, 60 * mm, mask="auto")
        c.setFillColor(colors.white)
        c.setFont("DVB", 32)
        c.drawCentredString(w / 2, h - 110 * mm, "TxPix F4GOP")
        c.setFillColor(NAVY)
        c.setFont("DVB", 21)
        c.drawCentredString(w / 2, h - 145 * mm, title)
        c.setFont("DV", 12)
        c.setFillColor(GREY)
        c.drawCentredString(w / 2, h - 156 * mm, T("Images en HF en mode hybride : l'image par Internet,",
                                                   "HF pictures in hybrid mode: the picture over the Internet,"))
        c.drawCentredString(w / 2, h - 163 * mm, T("une courte trame GMSK l'annonce sur l'air",
                                                   "a short GMSK frame announces it on the air"))
        c.drawCentredString(w / 2, h - 175 * mm, "Version %s" % VERSION)
        c.setFont("DVI", 10)
        c.drawCentredString(w / 2, h - 195 * mm, T("Dédié à Richard B. Come, W3WVG", "Dedicated to Richard B. Come, W3WVG"))
        c.setFont("DV", 10)
        c.drawCentredString(w / 2, 30 * mm, "F4GOP — Denis — IN98QR — f4gop.denis@gmail.com")
        c.drawCentredString(w / 2, 24 * mm, REPO)
        c.restoreState()

    s = [PageBreak(), Paragraph(T("Sommaire", "Contents"), ParagraphStyle("toct", parent=st["h1"]))]
    toc = TableOfContents()
    toc.levelStyles = [ParagraphStyle("t1", fontName="DVB", fontSize=10.5, leading=15),
                       ParagraphStyle("t2", fontName="DV", fontSize=9.5, leading=12.5, leftIndent=12, textColor=GREY)]
    s += [toc, PageBreak()]

    def two(a, b, wa=84, wb=84):
        return Table([[img(a, wa, raw=True), img(b, wb, raw=True)]], colWidths=[(wa + 4) * mm, (wb + 4) * mm])

    # ------------------------------------------------------------------ 1
    s.append(P(T("1. Présentation", "1. Introduction"), "h1"))
    s.append(P(T("<i>TxPix est dédié à Richard B. Come, W3WVG (Dick), d'Erie, Pennsylvanie, auteur d'EZ Pix et de "
                 "Digi-Sites, en remerciement pour son travail au service des radioamateurs qui échangent des images. "
                 "TxPix a été conçu par Denis F4GOP, qui en a choisi chaque fonction et l'a essayé sur l'air ; le code "
                 "a été écrit en grande partie avec l'aide de l'intelligence artificielle Claude (Anthropic).</i>",
                 "<i>TxPix is dedicated to Richard B. Come, W3WVG (Dick), of Erie, Pennsylvania, author of EZ Pix and "
                 "Digi-Sites, in thanks for his work for radio amateurs who exchange pictures. TxPix was designed by "
                 "Denis F4GOP, who chose each feature and tested it on the air; the code was written largely with "
                 "the help of the Claude artificial intelligence (Anthropic).</i>")))
    s.append(P(T("TxPix F4GOP échange des <b>photos en HF en mode hybride</b>, à la manière d'EZ Pix : l'image "
                 "elle-même passe <b>par Internet</b> (déposée sur votre site par FTP), et une <b>courte trame GMSK</b> "
                 "l'annonce sur l'air. Les stations qui la décodent téléchargent l'image et la vérifient : taille et "
                 "CRC32 identiques, ou l'image n'est pas affichée.",
                 "TxPix F4GOP exchanges <b>HF pictures in hybrid mode</b>, in the spirit of EZ Pix: the picture "
                 "itself goes <b>over the Internet</b> (uploaded to your web site by FTP), and a <b>short GMSK frame</b> "
                 "announces it on the air. Stations that decode it download the picture and check it: same size "
                 "and CRC32, or the picture is not shown.")))
    s += B(T(["Émission GMSK de <b>6,5 s</b> (dont 0,4 s de « trille » comme EZ Pix), 250 bauds, 1500 Hz, environ "
              "<b>260 Hz</b> de large : l'image peut être grande, l'émission reste courte. Depuis la 0.46, un code "
              "correcteur plus fort décode environ 2 dB plus bas.",
              "<b>Assistant de réglage</b> au premier lancement : station, carte son, poste, serveur, image d'essai.",
              "<b>Rx OK</b> renvoyé à l'émetteur (par radio et par Internet), avec le report en dB ; "
              "<b>stations TxPix en ligne</b>, <b>carte animée</b> des Rx OK, <b>sites des stations</b>.",
              "Image TX décorée à la souris : logo, images de correspondants, bulles, GIF animés, carte QSL, "
              "informations de votre station.",
              "<b>Messages texte</b> avec accusés de réception par Internet, traduits automatiquement.",
              "Poste piloté par CAT (Kenwood, Hamlib, FLRig, OmniRig, TCI), <b>partagé avec HFImage</b>, "
              "S-mètre réactif, <b>DATA auto</b>, <b>attente de fréquence libre</b>, coupe-QRM.",
              "7 langues, mise à jour automatique ; Windows 10 / 11, Windows 7 / 8 et Linux ; logiciel libre et "
              "gratuit (GNU GPL v3)."],
             ["GMSK transmission of <b>6.5 s</b> (including a 0.4 s EZ Pix-like \"trill\"), 250 baud, 1500 Hz, about "
              "<b>260 Hz</b> wide: the picture can be large, the transmission stays short. Since 0.46, a stronger "
              "error-correcting code decodes about 2 dB lower.",
              "<b>Setup wizard</b> on first start: station, sound card, rig, server, test picture.",
              "<b>Rx OK</b> sent back to the sender (by radio and over the Internet), with the report in dB; "
              "<b>TxPix stations online</b>, <b>animated map</b> of Rx OKs, <b>station sites</b>.",
              "TX picture decorated with the mouse: logo, pictures of other stations, bubbles, animated GIFs, QSL "
              "card, your station details.",
              "<b>Text messages</b> with acknowledgements over the Internet, translated automatically.",
              "Rig control by CAT (Kenwood, Hamlib, FLRig, OmniRig, TCI), <b>shared with HFImage</b>, responsive "
              "S-meter, <b>DATA auto</b>, <b>wait for clear frequency</b>, QRM cutter.",
              "7 languages, automatic updates; Windows 10 / 11, Windows 7 / 8 and Linux; free software (GNU GPL v3)."]))
    s += tip(T("le mode hybride a besoin d'Internet des deux côtés et d'un espace web (FTP) chez l'émetteur "
               "(chapitre 4). TxPix n'est pas compatible avec les trames d'EZ Pix : les deux stations doivent utiliser "
               "TxPix.",
               "hybrid mode needs the Internet on both sides and web space (FTP) at the sender (chapter 4). TxPix is "
               "not compatible with EZ Pix frames: both stations must use TxPix."), IMPORTANT)
    s.append(img(K + "principale.jpg", 150, T(
        "La fenêtre principale : Réception, grille des boutons, cascade, listes Stations et Rx OK à gauche ; "
        "l'image et les onglets à droite.",
        "The main window: Reception, button grid, waterfall, Stations and Rx OK lists on the left; the picture "
        "and the tabs on the right.")))
    s.append(P(T("Nouveautés depuis la 0.46", "New since 0.46"), "h2"))
    s += B(T(["<b>Mode réduit</b> pour les petits écrans ou pour garder HFImage à côté (chapitre 13).",
              "<b>Webcam</b> (bouton appareil photo), <b>glisser-déposer</b> d'une image ou d'un lien dans l'onglet TX, "
              "<b>copier / coller</b> les images (Ctrl+C, Ctrl+V) (chapitres 6 et 7).",
              "Bouton <b>ID</b> en CW, sur la cascade, ou les deux ; image reçue <b>retirée de l'écran</b> ou "
              "<b>supprimée</b> ; spectre plein et plus réactif.",
              "Liste des stations triée <b>A-Z ou par fréquence</b> ; « Sites des stations » qui <b>s'ajuste à la "
              "fenêtre</b> (chapitre 8).",
              "<b>Postes SDR</b> : Thetis / PowerSDR, SmartSDR (Flex) avec DAX, vrai TS-2000 (chapitre 5).",
              "Fenêtre <b>Nouveautés</b> avant chaque mise à jour (chapitre 2) ; <b>fichiers de diagnostic</b> et "
              "son de secours en cas de plantage (chapitre 14)."],
             ["<b>Compact mode</b> for small screens or to keep HFImage alongside (chapter 13).",
              "<b>Webcam</b> (camera button), <b>drag and drop</b> of a picture or a link onto the TX tab, <b>copy / paste</b> "
              "pictures (Ctrl+C, Ctrl+V) (chapters 6 and 7).",
              "<b>ID</b> button in CW, on the waterfall, or both; received picture <b>removed from the screen</b> or "
              "<b>deleted</b>; filled, more responsive spectrum.",
              "Station list sorted <b>A-Z or by frequency</b>; \"Station sites\" that <b>fits the window</b> (chapter 8).",
              "<b>SDR rigs</b>: Thetis / PowerSDR, SmartSDR (Flex) with DAX, genuine TS-2000 (chapter 5).",
              "<b>What's new</b> window before each update (chapter 2); <b>diagnostic files</b> and fallback sound "
              "in case of a crash (chapter 14)."]))

    # ------------------------------------------------------------------ 2
    s.append(PageBreak())
    s.append(P(T("2. Installation et mises à jour", "2. Installation and updates"), "h1"))
    s.append(P(T("Télécharger", "Download"), "h2"))
    s.append(P(T("Page du programme : <b>%s/releases/latest</b>" % REPO, "Program page: <b>%s/releases/latest</b>" % REPO)))
    s.append(table([[T("Système", "System"), T("Fichier", "File")],
                    ["Windows 10 / 11", "TxPix_F4GOP_Windows.zip"],
                    ["Windows 7 / 8", "TxPix_F4GOP_Win7.zip"],
                    [T("Linux (Ubuntu 22.04+, Debian 12, Mint 21…)", "Linux (Ubuntu 22.04+, Debian 12, Mint 21…)"),
                     "TxPix_F4GOP_Linux.tar.gz"]], [80, 90]))
    s.append(Spacer(1, 6))
    s += N(T(["Décompressez le dossier <b>TxPix_F4GOP</b> où vous voulez (Documents, Bureau, D:\\Radio…). "
              "Évitez « C:\\Program Files » : TxPix ne pourrait pas s'y mettre à jour tout seul.",
              "Lancez <b>TxPix_F4GOP.exe</b> (Linux : <b>TxPix_F4GOP</b> ; <b>sh installer_menu.sh</b> l'ajoute au menu "
              "et sur le bureau). Gardez tout le dossier ensemble : le programme a besoin de son dossier <b>_internal</b>.",
              "Windows SmartScreen peut afficher un avertissement : « Informations complémentaires », puis "
              "« Exécuter quand même ».",
              "Au premier lancement, TxPix demande où ranger ses fichiers : <b>Documents\\TxPix</b> (recommandé) ou un "
              "autre dossier. Si HFImage est installé, TxPix reprend ses réglages (poste, serveur, apparence, logo…).",
              "Si l'indicatif ou le serveur ne sont pas encore réglés, l'<b>assistant de réglage</b> s'ouvre (chapitre 3)."],
             ["Unzip the <b>TxPix_F4GOP</b> folder wherever you like (Documents, Desktop, D:\\Radio…). Avoid "
              "\"C:\\Program Files\": TxPix could not update itself there.",
              "Run <b>TxPix_F4GOP.exe</b> (Linux: <b>TxPix_F4GOP</b>; <b>sh installer_menu.sh</b> adds it to the menu "
              "and the desktop). Keep the whole folder together: the program needs its <b>_internal</b> folder.",
              "Windows SmartScreen may show a warning: \"More info\", then \"Run anyway\".",
              "On first start, TxPix asks where to keep its files: <b>Documents\\TxPix</b> (recommended) or another "
              "folder. If HFImage is installed, TxPix takes over its settings (rig, server, appearance, logo…).",
              "If the callsign or the server are not set yet, the <b>setup wizard</b> opens (chapter 3)."]))
    if fr:
        s.append(img("fr_dossier.jpg", 95, "Premier lancement : le dossier de TxPix."))
    s.append(P(T("Mise à jour automatique", "Automatic update"), "h2"))
    s.append(P(T("Au lancement, TxPix regarde sur GitHub s'il existe une nouvelle version. Si oui, un bandeau orange "
                 "l'annonce. <b>Mettre à jour</b> ouvre d'abord la fenêtre <b>Nouveautés</b> (comme HFImage) : ce que "
                 "change la nouvelle version et celle d'avant. Dans cette fenêtre, <b>Mettre à jour</b> la télécharge, "
                 "la vérifie (taille et empreinte SHA-256), ferme TxPix, remplace le programme et le relance ; <b>Plus "
                 "tard</b> referme la fenêtre. Aussi : roue crantée ⚙ → « Rechercher une mise à jour », et ⚙ → "
                 "« Nouveautés de TxPix… » pour relire les nouveautés de la version installée.",
                 "At start-up, TxPix checks GitHub for a new version. If there is one, an orange banner says so: "
                 "<b>Update</b> first opens the <b>What's new</b> window (as in HFImage): what the new version and "
                 "the one before it change. In that window, <b>Update</b> downloads it, checks it (size and SHA-256 "
                 "fingerprint), closes TxPix, replaces the program and starts it again; <b>Later</b> closes the "
                 "window. Also: gear wheel ⚙ → \"Check for updates\", and ⚙ → \"What's new in TxPix…\" to read the "
                 "news of the installed version again.")))
    s.append(img(K + "bandeau.jpg", 170, T("Le bandeau de mise à jour.", "The update banner."), crop=(0, 40, 1600, 110)))
    s.append(img(K + "nouveautes.jpg", 110, T("La fenêtre Nouveautés, avant la mise à jour.",
                                               "The What's new window, before the update.")))

    # ------------------------------------------------------------------ 3
    s.append(PageBreak())
    s.append(P(T("3. Premier lancement : l'assistant de réglage", "3. First start: the setup wizard"), "h1"))
    s.append(P(T("L'assistant vous guide en <b>5 étapes</b>. Chaque étape a un bouton <b>Passer</b> : vous pouvez la "
                 "régler plus tard dans l'onglet Réglages. Il se relance à tout moment : ⚙ → <b>Assistant de réglage…</b>",
                 "The wizard guides you through <b>5 steps</b>. Each step has a <b>Skip</b> button: you can set it later "
                 "in the Settings tab. Run it again at any time: ⚙ → <b>Setup wizard…</b>")))
    s += N(T(["<b>Votre station</b> : indicatif, prénom et locator. Le locator est vérifié et votre position s'affiche "
              "sur une petite carte.",
              "<b>La carte son</b> : sortie vers le poste et entrée depuis le poste (souvent « USB Audio CODEC »). "
              "<b>Tester la sortie (1 kHz)</b> doit s'entendre dans le moniteur du poste ; la barre « Son reçu du poste » "
              "doit bouger avec le bruit de la bande.",
              "<b>Le poste</b> : « Choisir le poste et le port… » ouvre la fenêtre Poste radio (chapitre 5) ; "
              "<b>Tester le CAT</b> affiche la fréquence et le S-mètre lus. Sans CAT, TxPix émet quand même (VOX).",
              "<b>Le serveur d'images</b> : serveur FTP, identifiant, mot de passe, dossier et lien public. "
              "<b>Tester le serveur</b> dépose un petit fichier, le relit par le lien public et explique un échec en "
              "clair (mot de passe refusé, dossier absent, lien public faux…). « Quel hébergement choisir ? » : chapitre 4.",
              "<b>C'est prêt</b> : résumé avec ✓ (réglé et vérifié), ? (réglé, pas encore testé) ou ⚠ (à revoir), et "
              "<b>Envoyer une image d'essai</b> : le logo TxPix part sur la fréquence du poste."],
             ["<b>Your station</b>: callsign, first name and locator. The locator is checked and your position is "
              "shown on a small map.",
              "<b>Sound card</b>: output to the rig and input from the rig (often \"USB Audio CODEC\"). "
              "<b>Test output (1 kHz)</b> should be heard in the rig's monitor; the \"Audio from the radio\" bar should "
              "move with the band noise.",
              "<b>Radio</b>: \"Choose radio and port…\" opens the Rig window (chapter 5); <b>Test CAT</b> shows the "
              "frequency and S-meter read. Without CAT, TxPix still transmits (VOX).",
              "<b>Image server</b>: FTP server, login, password, folder and public link. <b>Test the server</b> "
              "uploads a small file, reads it back through the public link and explains a failure in plain words "
              "(password refused, missing folder, wrong public link…). \"Which hosting to choose?\": chapter 4.",
              "<b>All set</b>: summary with ✓ (set and checked), ? (set, not tested yet) or ⚠ (to check), and "
              "<b>Send a test image</b>: the TxPix logo goes out on the rig's frequency."]))
    s.append(Spacer(1, 4))
    s.append(Table([[img(K + "assistant1.jpg", 80, raw=True), img(K + "assistant4.jpg", 80, raw=True)],
                    [img(K + "assistant5.jpg", 80, raw=True),
                     P(T("<i>En haut : étape 1 (votre station) et étape 4 (le serveur d'images). À gauche : étape 5, "
                         "le résumé et l'image d'essai.</i>",
                         "<i>Top: step 1 (your station) and step 4 (image server). Left: step 5, the summary and the "
                         "test picture.</i>"))]],
                   colWidths=[84 * mm, 84 * mm], style=[("VALIGN", (0, 0), (-1, -1), "MIDDLE")]))

    # ------------------------------------------------------------------ 4
    s.append(PageBreak())
    s.append(P(T("4. Quel hébergement choisir ?", "4. Which hosting to choose?"), "h1"))
    s.append(P(T("Pour envoyer des images, il vous faut un <b>espace web</b> où TxPix dépose l'image par FTP, et "
                 "l'<b>adresse web publique</b> de ce même dossier, par laquelle les autres stations la téléchargent. "
                 "Pour seulement recevoir, aucun hébergement n'est nécessaire.",
                 "To send pictures you need <b>web space</b> where TxPix uploads the picture by FTP, and the <b>public "
                 "web address</b> of that same folder, from which the other stations download it. To receive only, no "
                 "hosting is needed.")))
    s.append(P(T("Le plus simple : dans Serveur hybride (ou l'étape 4 de l'assistant), choisissez <b>Mon hébergeur</b> "
                 "dans la liste (QSL.net, Free Pages Perso, hébergement cPanel, OVH…), puis tapez votre identifiant "
                 "(et l'adresse de votre site si TxPix la demande) : le serveur FTP, le dossier et le lien public se "
                 "remplissent seuls. Il ne reste que le mot de passe.",
                 "The simplest way: in Hybrid server (or step 4 of the wizard), choose <b>My hosting</b> in the list "
                 "(QSL.net, Free Pages Perso, cPanel hosting, OVH…), then type your login (and your site address if "
                 "TxPix asks for it): the FTP server, folder and public link fill in by themselves. Only the password "
                 "is left.")))
    s.append(P(T("Ce que l'hébergement doit offrir", "What the hosting must offer"), "h2"))
    s += B(T(["Un accès <b>FTP</b> (port 21) ou <b>FTP sécurisé (TLS)</b> en écriture. Le SFTP (SSH) n'est pas pris en charge.",
              "Une adresse web (http ou https) qui montre les fichiers déposés, sans page de connexion.",
              "Un <b>lien public court</b> : il part dans la trame radio, environ 50 caractères au plus "
              "(TxPix ajoute lui-même « txpix/ » quand le dossier est partagé avec HFImage).",
              "Quelques mégaoctets suffisent : TxPix efface lui-même les anciennes images (« Images gardées sur le "
              "serveur », 10 par défaut)."],
             ["<b>FTP</b> (port 21) or <b>secure FTP (TLS)</b> write access. SFTP (SSH) is not supported.",
              "A web address (http or https) that shows the uploaded files, without a login page.",
              "A <b>short public link</b>: it goes in the radio frame, about 50 characters at most (TxPix adds "
              "\"txpix/\" by itself when the folder is shared with HFImage).",
              "A few megabytes are enough: TxPix deletes old pictures itself (\"Images kept on the server\", 10 by "
              "default)."]))
    s.append(P(T("Les choix possibles", "Possible choices"), "h2"))
    s.append(table([[T("Hébergement", "Hosting"), T("Prix", "Price"), T("Remarques", "Notes")],
                    ["QSL.net", T("gratuit", "free"),
                     T("réservé aux radioamateurs licenciés ; site www.qsl.net/votre-indicatif, envoi par ftp.qsl.net avec "
                       "l'identifiant et le mot de passe reçus à l'inscription ; une page radioamateur doit être mise en "
                       "ligne dans les 60 jours.",
                       "for licensed radio amateurs only; site www.qsl.net/your-call, upload to ftp.qsl.net with the "
                       "login and password received when signing up; an amateur radio page must be put online within "
                       "60 days.")],
                    [T("Pages perso du fournisseur d'accès", "Your ISP's personal pages"), T("souvent compris", "often included"),
                     T("si votre fournisseur Internet en propose encore, avec un accès FTP.",
                       "if your Internet provider still offers them, with FTP access.")],
                    [T("Hébergement web payant", "Paid web hosting"), T("quelques euros par mois", "a few euros a month"),
                     T("toute offre « hébergement web » avec FTP ; un nom de domaine court donne un lien court.",
                       "any \"web hosting\" plan with FTP; a short domain name gives a short link.")],
                    ["InfinityFree", T("gratuit", "free"),
                     T("<b>déconseillé</b> : sa protection anti-robots empêche les autres TxPix de télécharger vos "
                       "images (seuls les navigateurs passent). Même chose pour les hébergeurs gratuits du même genre.",
                       "<b>not recommended</b>: its anti-bot protection stops other TxPix stations from downloading "
                       "your pictures (only web browsers get through). Same for similar free hosts.")],
                    [T("Votre propre serveur", "Your own server"), "—",
                     T("NAS ou PC allumé en permanence, avec serveur FTP et web joignables depuis Internet "
                       "(adresse publique, ports ouverts).",
                       "NAS or PC always on, with FTP and web servers reachable from the Internet (public address, "
                       "open ports).")]], [42, 30, 98]))
    s.append(P(T("Exemple : QSL.net", "Example: QSL.net"), "h2"))
    s.append(table([[T("Champ", "Field"), T("Valeur", "Value")],
                    [T("Serveur FTP", "FTP server"), "ftp.qsl.net"],
                    ["Port", "21"],
                    [T("Identifiant / mot de passe", "Login / password"), T("ceux de votre compte QSL.net", "those of your QSL.net account")],
                    [T("Dossier sur le serveur", "Folder on the server"), "txpix"],
                    [T("Lien public du dossier", "Public link of the folder"), "https://www.qsl.net/f4gop/txpix/"]], [60, 110]))
    s += tip(T("le lien public doit montrer <b>le même dossier</b> que celui où le FTP dépose. Si « Tester le serveur » dit "
               "que le fichier n'est pas visible au lien public, ouvrez ce lien dans un navigateur : vous devez y voir "
               "le dossier, pas une page d'accueil.",
               "the public link must show <b>the same folder</b> the FTP uploads to. If \"Test the server\" says the "
               "file is not visible at the public link, open that link in a browser: you should see the folder, not "
               "a home page."), TIP)

    # ------------------------------------------------------------------ 5
    s.append(PageBreak())
    s.append(P(T("5. Réglages", "5. Settings"), "h1"))
    s.append(P(T("Onglet <b>Réglages</b> : les mêmes valeurs que l'assistant, et d'autres.",
                 "<b>Settings</b> tab: the same values as the wizard, and more.")))
    s.append(img(K + "reglages1.jpg", 160, T("Réglages : Station, Carte son, Poste radio, Serveur hybride, Apparence.",
                                              "Settings: Station, Sound card, Rig, Hybrid server, Appearance.")))
    s.append(P(T("Station", "Station"), "h2"))
    s += B(T(["<b>Indicatif</b> et <b>Prénom</b> (le prénom s'affiche chez les autres stations). <b>Locator</b> : il "
              "part dans les trames d'image et de Rx OK, pour la carte.",
              "<b>Fréquence centrale</b> : 1500 Hz par défaut (la même chez tout le monde). Qualité JPEG, annonce "
              "répétée 1×, 2× ou 3×, contraste de la cascade, « Disposition d'origine ».",
              "<b>Bouton ID</b> : <b>CW</b> (votre indicatif en Morse), <b>Cascade</b> (votre indicatif écrit en "
              "tonalités, lisible sur la cascade des autres stations) ou <b>Les deux</b>.",
              "« Traduire les messages reçus », « Demander avant de fermer », <b>Ma station (infos sur les images)…</b> "
              "(ci-dessous)."],
             ["<b>Callsign</b> and <b>First name</b> (the name shows at other stations). <b>Locator</b>: it goes in "
              "the picture and Rx OK frames, for the map.",
              "<b>Centre frequency</b>: 1500 Hz by default (the same for everybody). JPEG quality, announcement "
              "repeated 1×, 2× or 3×, waterfall contrast, \"Default layout\".",
              "<b>ID button</b>: <b>CW</b> (your callsign in Morse), <b>Waterfall</b> (your callsign written with "
              "tones, readable on the other stations' waterfalls) or <b>Both</b>.",
              "\"Translate received messages\", \"Ask before closing\", <b>My station (info on pictures)…</b> (below)."]))
    s.append(P(T("Carte son", "Sound card"), "h2"))
    s += B(T(["Kenwood (TS-590, TS-890, TS-990…) : sortie « Haut-parleurs (USB Audio CODEC) » et entrée "
              "« Microphone (USB Audio CODEC) », de préférence en [MME].",
              "<b>Niveau d'émission</b> : réglez-le pour que l'ALC du poste ne bouge pas. <b>Actualiser</b> relit les "
              "cartes son ; <b>Tester la sortie (1 kHz)</b> envoie 2 s de tonalité sans passer en émission.",
              "Windows : clic droit sur l'icône du haut-parleur → Paramètres de son → la sortie « USB Audio CODEC » : "
              "volume non coupé et <b>Son spatial désactivé</b>. Avec le Son spatial, rien n'arrive au poste (ni ALC, ni "
              "puissance) alors que le PTT marche.",
              "<b>Coupe-QRM à la réception</b> (chapitre 13), écoute automatique au lancement, Rx OK automatique."],
             ["Kenwood (TS-590, TS-890, TS-990…): output \"Speakers (USB Audio CODEC)\" and input "
              "\"Microphone (USB Audio CODEC)\", preferably [MME].",
              "<b>TX level</b>: set it so that the rig's ALC does not move. <b>Refresh</b> reads the sound cards again; "
              "<b>Test output (1 kHz)</b> sends a 2 s tone without transmitting.",
              "Windows: right-click the speaker icon → Sound settings → the \"USB Audio CODEC\" output: volume not "
              "muted and <b>Spatial sound off</b>. With Spatial sound on, nothing reaches the rig (no ALC, no power) "
              "even though PTT works.",
              "<b>Receive QRM cutter</b> (chapter 13), listen at start-up, automatic Rx OK."]))
    s.append(P(T("Poste radio (CAT / PTT)", "Rig control (CAT / PTT)"), "h2"))
    s.append(P(T("Mêmes réglages qu'HFImage : Kenwood en direct, plus de 300 postes par Hamlib, FLRig, OmniRig, TCI, "
                 "commandes personnalisées ; PTT par VOX, CAT, DTR ou RTS. <b>Tester le CAT</b> et <b>Tester le PTT</b> "
                 "vérifient la liaison. Le bouton <b>DATA auto</b> (à côté de la fréquence) passe le poste de LSB à "
                 "LSB-DATA (ou USB à USB-DATA, FM à FM-DATA pour la SSTV numérique en FM sur 144 MHz) juste avant "
                 "chaque émission, puis le remet comme avant (en FM : Kenwood en direct, Hamlib ou FLRig ; "
                 "OmniRig et TCI n'ont pas de mode FM-DATA). "
                 "<b>OK</b> et <b>Annuler</b> sont sous les boutons de test (touche Entrée = OK, Échap = Annuler) ; "
                 "sur un petit écran, la fenêtre se redimensionne et une barre de défilement apparaît. "
                 "Commandes personnalisées, exemples de PTT marche / arrêt : Icom IC-7300 <b>FE FE 94 E0 1C 00 01 FD</b> / "
                 "<b>FE FE 94 E0 1C 00 00 FD</b> ; Yaesu récents <b>TX1;</b> / <b>TX0;</b> ; Kenwood <b>TX1;</b> / <b>RX;</b> ; "
                 "anciens Yaesu FT-817/857/897 <b>00 00 00 00 08</b> / <b>00 00 00 00 88</b> (TxPix les envoie lentement, "
                 "avec 2 bits de stop, comme ces postes le demandent). Une commande en hexadécimal doit avoir un nombre "
                 "pair de chiffres (2 par octet) : sinon TxPix le signale avant le test du PTT. Interface avec plusieurs ports "
                 "COM (DigiMaster, SignaLink…) : le port CAT n'est pas forcément celui du PTT ; si le poste passe en émission "
                 "dès « Tester le CAT », ce port commande le PTT par RTS : choisissez PTT « RTS » sur ce port.",
                 "Same settings as HFImage: Kenwood directly, over 300 rigs via Hamlib, FLRig, OmniRig, TCI, custom "
                 "commands; PTT by VOX, CAT, DTR or RTS. <b>Test CAT</b> and <b>Test PTT</b> check the link. The "
                 "<b>DATA auto</b> button (next to the frequency) switches the rig from LSB to LSB-DATA (or USB to "
                 "USB-DATA, FM to FM-DATA for digital SSTV in FM on 144 MHz) just before each transmission, then back "
                 "(in FM: Kenwood direct, Hamlib or FLRig; OmniRig and TCI have no FM-DATA mode). <b>OK</b> and <b>Cancel</b> are under the "
                 "test buttons (Enter key = OK, Esc = Cancel); on a small screen the window can be resized and a "
                 "scroll bar appears. Custom commands, PTT ON / OFF examples: Icom IC-7300 <b>FE FE 94 E0 1C 00 01 FD</b> / "
                 "<b>FE FE 94 E0 1C 00 00 FD</b>; newer Yaesu <b>TX1;</b> / <b>TX0;</b>; Kenwood <b>TX1;</b> / <b>RX;</b>; "
                 "older Yaesu FT-817/857/897 <b>00 00 00 00 08</b> / <b>00 00 00 00 88</b> (TxPix sends them slowly, "
                 "with 2 stop bits, as these rigs need). A hexadecimal command must have an even number of digits "
                 "(2 per byte): otherwise TxPix warns you before the PTT test. Interface with several COM ports "
                 "(DigiMaster, SignaLink…): the CAT port is not always the PTT port; if the rig transmits as soon as you click "
                 "“Test CAT”, that port keys PTT with RTS: choose PTT “RTS” on that port.")))
    s.append(img(K + "poste.jpg", 150, T("La fenêtre Poste radio : liaison CAT, PTT, S-mètre, partage avec HFImage.",
                                          "The Rig window: CAT link, PTT, S-meter, sharing with HFImage.")))
    s.append(P(T("Postes SDR, Flex et TS-2000", "SDR rigs, Flex and TS-2000"), "h2"))
    s.append(table([[T("Poste / logiciel", "Rig / software"), T("Réglage dans TxPix", "Setting in TxPix")],
                    ["Thetis / PowerSDR", T("« Kenwood » sur le port CAT de Thetis (paire de ports virtuels, par ex. "
                                            "COM6 ↔ COM7) ; TxPix le reconnaît (commande ZZFA) et passe en émission par "
                                            "ZZTX. Son : câbles VAC 1.",
                                            "\"Kenwood\" on Thetis's CAT port (pair of virtual ports, e.g. COM6 ↔ COM7); "
                                            "TxPix recognises it (ZZFA command) and transmits with ZZTX. Audio: VAC 1 cables.")],
                    ["SmartSDR (Flex)", T("CAT de SmartSDR en « Kenwood TS-2000 » ; son : DAX RX et DAX TX.",
                                          "SmartSDR CAT as \"Kenwood TS-2000\"; audio: DAX RX and DAX TX.")],
                    ["Kenwood TS-2000", T("reconnu tout seul : PTT par la commande TX; (le TS-2000 ignore TX1).",
                                          "recognised automatically: PTT with the TX; command (the TS-2000 ignores TX1).")]],
                   [38, 132]))
    s.append(Spacer(1, 6))
    s.append(P(T("S-mètre", "S-meter"), "h2"))
    s.append(P(T("Le S-mètre est lu par CAT deux fois par seconde et bouge comme une aiguille (montée rapide, retombée "
                 "douce). Kenwood TS-890 / TS-990, en direct ou par Hamlib : TxPix lit la valeur brute du poste et la "
                 "convertit avec sa propre table. Si l'affichage ne correspond pas à votre poste (par exemple TxPix "
                 "indique S5 quand le poste indique S2), réglez <b>Correction du S-mètre (dB)</b> dans la fenêtre Poste "
                 "radio : -18 dans cet exemple (6 dB par point S). Un clic sur le S-mètre de TxPix écrit dans le journal "
                 "comment il est lu.",
                 "The S-meter is read by CAT twice a second and moves like a needle (quick rise, gentle fall). Kenwood "
                 "TS-890 / TS-990, directly or through Hamlib: TxPix reads the rig's raw value and converts it with its "
                 "own table. If the display does not match your rig (for example TxPix shows S5 while the rig shows "
                 "S2), set <b>S-meter correction (dB)</b> in the Rig window: -18 in this example (6 dB per S unit). A "
                 "click on TxPix's S-meter writes in the event log how it is read.")))
    s.append(P(T("Serveur hybride (FTP)", "Hybrid server (FTP)"), "h2"))
    s.append(P(T("Serveur FTP, identifiant, mot de passe, dossier, <b>lien public</b> et nombre d'images gardées "
                 "(chapitre 4). <b>Tester le serveur</b> dépose un petit fichier et vérifie qu'on le relit par le lien public. "
                 "Le bouton <b>Afficher</b>, à côté du mot de passe, permet de le relire ; un second clic le cache.",
                 "FTP server, login, password, folder, <b>public link</b> and number of pictures kept (chapter 4). "
                 "<b>Test the server</b> uploads a small file and checks it can be read back through the public link. "
                 "The <b>Show</b> button next to the password lets you read it again; a second click hides it.")))
    s.append(P(T("Ma station (infos sur les images)", "My station (info on pictures)"), "h2"))
    s.append(Table([[img(K + "mastation.jpg", 82, raw=True),
                     P(T("Réglages → <b>Ma station…</b> (ou ⚙) : poste, puissance, antenne, QTH et un texte libre, "
                         "avec l'indicatif, le locator, la fréquence lue par CAT et l'heure UTC. Cochez « Ajouter ces "
                         "informations sur les images émises » : un bandeau les inscrit en bas (ou en haut) de chaque "
                         "image envoyée. Police, couleurs et opacité se règlent, l'aperçu montre le résultat.",
                         "Settings → <b>My station…</b> (or ⚙): rig, power, antenna, QTH and a free text, with the "
                         "callsign, locator, frequency read by CAT and UTC time. Tick \"Add this information to sent "
                         "images\": a banner writes them at the bottom (or top) of each picture sent. Font, colours "
                         "and opacity can be set; the preview shows the result."))]],
                   colWidths=[88 * mm, 82 * mm], style=[("VALIGN", (0, 0), (-1, -1), "TOP")]))
    s.append(img(K + "reglages2.jpg", 150, T(
        "Réglages, plus bas : Site web / Digi-Sites, stations en ligne, dossier de TxPix et mises à jour.",
        "Settings, further down: Website / Digi-Sites, stations online, TxPix folder and updates.")))

    # ------------------------------------------------------------------ 6
    s.append(PageBreak())
    s.append(P(T("6. Recevoir des images", "6. Receiving pictures"), "h1"))
    s += N(T(["Mettez le poste sur la fréquence de trafic (par exemple 7,058 MHz en LSB) et allumez <b>Écoute</b>.",
              "La cascade défile de haut en bas ; une trame TxPix y fait un trait d'environ 260 Hz de large, "
              "précédé de la trille.",
              "Les voyants s'allument l'un après l'autre : <b>Signal</b> (il clignote tant que du son arrive), "
              "<b>Sync</b>, <b>Trame</b>, <b>Téléch.</b> (téléchargement), <b>Image</b>.",
              "L'image est téléchargée, vérifiée (taille et CRC32), affichée en grand et rangée dans "
              "Documents\\TxPix\\Images reçues.",
              "Elle prévient aussitôt l'émetteur par Internet (Rx OK) ; <b>Envoyer Rx OK</b> le confirme aussi par radio."],
             ["Tune the rig to the operating frequency (for example 7.058 MHz LSB) and switch <b>Receive</b> on.",
              "The waterfall scrolls downwards; a TxPix frame draws a trace about 260 Hz wide, after the trill.",
              "The lights come on one after the other: <b>Signal</b> (it blinks while audio comes in), <b>Sync</b>, "
              "<b>Frame</b>, <b>Downl.</b> (download), <b>Image</b>.",
              "The picture is downloaded, checked (size and CRC32), shown full size and saved in "
              "Documents\\TxPix\\Images reçues.",
              "It tells the sender straight away over the Internet (Rx OK); <b>Send Rx OK</b> also confirms it by radio."]))
    s.append(P(T("La fenêtre Réception", "The Reception panel"), "h2"))
    s.append(P(T("S-mètre (lu par CAT), niveau d'entrée, S/N, tableau TX / RX (mode, largeur, débit, taille, écart "
                 "de fréquence, transfert) et vignette avec l'indicatif du correspondant. La ligne <b>En écoute depuis</b> "
                 "montre que la réception continue après une émission ou une longue attente.",
                 "S-meter (read by CAT), input level, S/N, TX / RX table (mode, width, rate, size, frequency offset, "
                 "transfer) and thumbnail with the other station's callsign. The <b>Listening since</b> line shows that "
                 "reception goes on after a transmission or a long wait.")))
    s.append(P(T("La barre <b>RX</b> montre le niveau d'entrée de la carte son : <b>verte</b> entre -45 et -20 dBFS avec le "
                 "seul bruit de la bande (bon niveau), <b>bleue</b> si trop faible, <b>orange</b> si un peu fort, <b>rouge</b> si la carte "
                 "son sature. Un clic dessus explique le réglage. Coupez aussi le NR, le notch et le noise blanker du poste.",
                 "The <b>RX</b> bar shows the sound card input level: <b>green</b> between -45 and -20 dBFS with band "
                 "noise only (good level), <b>blue</b> if too low, <b>orange</b> if a bit high, <b>red</b> if the sound card is "
                 "clipping. Click it for advice. Also switch off the rig's NR, notch and noise blanker.")))
    s.append(img(K + "niveau_rx.jpg", 165, T("Régler le niveau de réception (barre RX) et les postes.",
                                               "Setting the receive level (RX bar) and the radios.")))
    s.append(P(T("Au-dessus de la cascade, le <b>spectre</b> est rempli et suit le signal sans retard, comme dans "
                 "HFImage.",
                 "Above the waterfall, the <b>spectrum</b> is filled and follows the signal without delay, as in "
                 "HFImage.")))
    s.append(P(T("L'image reçue", "The received picture"), "h2"))
    s += B(T(["Clic droit sur l'image reçue : <b>Copier l'image</b> (Ctrl+C : elle se colle dans un courriel, Word, "
              "Paint…), <b>Retirer de l'écran</b> (l'image reste dans le dossier) ou <b>Supprimer l'image…</b> "
              "(le fichier est effacé, après confirmation)."],
             ["Right-click the received picture: <b>Copy the picture</b> (Ctrl+C: it pastes into an e-mail, Word, "
              "Paint…), <b>Remove from screen</b> (the picture stays in the folder) or <b>Delete the picture…</b> (the "
              "file is deleted, after confirmation)."]))
    s.append(P(T("30 dernières RX et 30 dernières TX", "Last 30 RX and Last 30 TX"), "h2"))
    s.append(img(K + "galerie.jpg", 150))
    s += B(T(["Clic : l'image s'ouvre dans une fenêtre. Clic droit : <b>Copier l'image</b>, <b>Renvoyer cette image en TX</b> (elle repart entière sous votre "
              "indicatif), <b>Répondre avec cette image</b> (incrustée dans la vôtre), <b>Ajouter cette image à mon "
              "image TX</b>, Afficher.",
              "Clic droit aussi : <b>Supprimer cette image</b>, ou <b>Vider la liste RX…</b> / <b>Vider la liste TX…</b> "
              "(effacement définitif des fichiers, après confirmation)."],
             ["Click: the picture opens in a window. Right-click: <b>Copy the picture</b>, <b>Resend this image (TX)</b> (it goes out whole under your "
              "callsign), <b>Reply with this image</b> (inset in yours), <b>Add this image to my TX image</b>, Show.",
              "Right-click too: <b>Delete this image</b>, or <b>Clear the RX list…</b> / <b>Clear the TX list…</b> "
              "(files deleted for good, after confirmation)."]))

    # ------------------------------------------------------------------ 7
    s.append(PageBreak())
    s.append(P(T("7. Envoyer une image", "7. Sending a picture"), "h1"))
    s.append(img(K + "tx.jpg", 165, T("Onglet TX : l'image prête à partir.", "TX tab: the picture ready to go.")))
    s += N(T(["Choisissez l'image : bouton <b>Image…</b>, clic sur l'aperçu vide, clic droit → <b>Coller l'image "
              "(Ctrl+V)</b>, une image de « 30 dernières RX / TX », une image (ou son lien) <b>glissée</b> depuis "
              "l'Explorateur ou le navigateur dans l'onglet TX, ou une photo de la <b>webcam</b> (bouton appareil photo). "
              "Taille : Originale, 1920 … 640 px.",
              "Décorez-la si vous voulez (ci-dessous), puis cliquez <b>ÉMISSION</b>. Le bouton devient "
              "<b>■ ARRÊTER</b> : un clic annule l'envoi ou coupe l'émission en cours.",
              "TxPix dépose l'image sur votre serveur, vérifie son lien public, puis émet la trame GMSK (6,5 s). "
              "Le journal suit chaque étape. La liste <b>Rx OK</b> repart de zéro : elle montre qui a reçu cette image."],
             ["Choose the picture: <b>Image…</b> button, click on the empty preview, right-click → <b>Paste image "
              "(Ctrl+V)</b>, a picture from \"Last 30 RX / TX\", a picture (or its link) <b>dragged</b> from Explorer "
              "or the browser onto the TX tab, or a <b>webcam</b> photo (camera button). Size: Original, 1920 … 640 px.",
              "Decorate it if you like (below), then click <b>TRANSMIT</b>. The button becomes <b>■ STOP</b>: a click "
              "cancels the sending or cuts the transmission in progress.",
              "TxPix uploads the picture to your server, checks its public link, then sends the GMSK frame (6.5 s). "
              "The event log follows each step. The <b>Rx OK</b> list starts again from zero: it shows who received "
              "this picture."]))
    s.append(P(T("<b>Émission immédiate</b> : 3 s après la dernière modification de l'image, TxPix la dépose déjà sur "
                 "le serveur ; au clic sur ÉMISSION, l'annonce part tout de suite. Le bouton montre où en est l'envoi : "
                 "« ■ Dépôt 40 % », « ■ Vérification », « ■ Fréquence occupée », « ■ EN ÉMISSION ». Avec une liaison "
                 "Internet lente, choisissez aussi une taille de 800 ou 1024 px : le fichier est 2 à 4 fois plus petit. "
                 "Case « Déposer l'image à l'avance » dans Serveur hybride.",
                 "<b>Instant transmission</b>: 3 s after the last change to the picture, TxPix already uploads it to "
                 "the server; when you click TRANSMIT, the announcement goes out at once. The button shows how far the "
                 "sending has got: \"■ Upload 40 %\", \"■ Checking\", \"■ Frequency busy\", \"■ ON AIR\". With a slow "
                 "Internet link, also choose a size of 800 or 1024 px: the file is 2 to 4 times smaller. \"Upload the "
                 "picture in advance\" box in Hybrid server.")))
    s.append(P(T("Clic droit sur l'image TX → <b>Copier l'image TX (Ctrl+C)</b> : l'image décorée, telle qu'elle partira, "
                 "se colle dans un autre programme.",
                 "Right-click the TX picture → <b>Copy the TX image (Ctrl+C)</b>: the decorated picture, as it will go "
                 "out, can be pasted into another program.")))
    s.append(KeepTogether([P(T("Photo avec la webcam", "Photo with the webcam"), "h2"), Table([[img(K + "webcam.jpg", 88, raw=True),
                     P(T("Bouton <b>appareil photo</b> (à côté de la taille de l'image) ou clic droit → « Photo avec la webcam… ». "
                         "Choisissez la caméra et la résolution ; « Effet miroir » ne change que l'aperçu. <b>Prendre la "
                         "photo</b> (avec un compte à rebours de 3 s si la case est cochée), puis <b>Utiliser cette photo</b> : la photo "
                         "va dans l'onglet TX et dans le dossier TX. La caméra est relâchée dès que la fenêtre se ferme.",
                         "<b>Camera</b> button (next to the picture size) or right-click → \"Photo with the webcam…\". Choose "
                         "the camera and the resolution; \"Mirror view\" only changes the preview. <b>Take the "
                         "photo</b> (with a 3 s countdown if the box is ticked), then <b>Use this photo</b>: the photo goes to the "
                         "TX tab and the TX folder. The camera is released as soon as the window closes."))]],
                   colWidths=[92 * mm, 78 * mm], style=[("VALIGN", (0, 0), (-1, -1), "TOP")])]))
    s.append(P(T("Attendre fréquence libre", "Wait for clear frequency"), "h2"))
    s.append(P(T("Case sous la grille des boutons. Cochée, TxPix n'émet pas tant que la fréquence est occupée : une "
                 "station de la liste est <b>en rouge</b> (en émission) sur la <b>même bande</b>, ou une trame TxPix est "
                 "en cours de réception. Une station reste rouge seulement pendant que son poste émet vraiment (pas pendant le dépôt de l'image ni pendant sa propre attente) ; une station rouge depuis plus de 2 minutes ne bloque pas. Dès qu'elle est libre, TxPix attend encore 2 secondes puis émet ; au bout de "
                 "5 minutes, il émet quand même. Le bruit de la bande ne bloque pas l'émission. ■ ARRÊTER annule l'attente.",
                 "Box under the button grid. When ticked, TxPix does not transmit while the frequency is busy: a station "
                 "in the list is <b>red</b> (transmitting) on the <b>same band</b>, or a TxPix frame is being received. "
                 "A station is red only while its rig is really on the air (not while it uploads its picture or waits "
                 "itself); a station red for more than 2 minutes does not block. As soon as it is clear, TxPix waits 2 more seconds then transmits; after 5 minutes it transmits "
                 "anyway. Band noise does not block the transmission. ■ STOP cancels the wait.")))
    s.append(P(T("Décorer l'image à la souris", "Decorating the picture with the mouse"), "h2"))
    s += B(T(["Clic sur un logo, une image incrustée ou une bulle : il est choisi (cadre jaune) ; glisser pour le "
              "placer, molette pour la taille, Maj + molette pour tourner, Suppr pour l'enlever, double-clic sur un "
              "texte pour le modifier ; clic droit : menu complet.",
              "<b>Image du correspondant</b> + « … » : jusqu'à 8 images incrustées, forme, perspective, légende "
              "« de F5XYZ — -7 dB ».",
              "<b>Logo</b> : votre logo (un PNG à fond transparent est posé sans cadre).",
              "<b>Bulles…</b> : parole, pensée, cri, cartouche, néon, bandeau défilant, émoticônes ; animées, "
              "l'image part en GIF animé (2 Mo au plus).",
              "<b>Txt inclus</b> : le texte de « Envoi Texte » en bandeau en bas de l'image (à part des infos de « Ma "
              "station » : pensez à changer les deux). Les <b>GIF animés</b> partent "
              "toujours animés."],
             ["Click on a logo, inset picture or bubble: it is selected (yellow frame); drag to move it, wheel for "
              "the size, Shift + wheel to rotate, Del to remove, double-click a text to edit it; right-click: "
              "full menu.",
              "<b>Correspondent's image</b> + \"…\": up to 8 inset pictures, shape, perspective, caption "
              "\"from F5XYZ — -7 dB\".",
              "<b>Logo</b>: your logo (a PNG with a transparent background is placed without a frame).",
              "<b>Bubbles…</b>: speech, thought, shout, cartouche, neon, scrolling banner, emoji; when animated, the "
              "picture goes out as an animated GIF (2 MB at most).",
              "<b>Incl. text</b>: the text of \"Send Text\" as a banner at the bottom of the picture "
              "(separate from \"My station\": remember to change both). <b>Animated GIFs</b> always go "
              "out animated."]))
    s.append(P(T("Les autres boutons", "The other buttons"), "h2"))
    s.append(table([[T("Bouton", "Button"), T("Rôle", "What it does")],
                    [T("Accord", "Tune"), T("porteuse de 3 s à la fréquence centrale (boîte d'accord, ALC)",
                                            "3 s carrier on the centre frequency (tuner, ALC)")],
                    ["ID", T("votre indicatif en CW (20 mots/min), sur la cascade, ou les deux (Réglages → Bouton ID)",
                             "your callsign in CW (20 wpm), on the waterfall, or both (Settings → ID button)")],
                    [T("Envoi Texte", "Send Text"), T("message texte par radio, avec accusés (chapitre 9)",
                                                      "text message by radio, with acknowledgements (chapter 9)")],
                    ["WAVE", T("fichiers WAV : begin.wav avant chaque émission, end.wav après, enregistrement du son reçu",
                               "WAV files: begin.wav before each transmission, end.wav after, recording of received audio")],
                    ["IMG/QSL", T("carte QSL : style, cadres, modèles, textes", "QSL card: style, frames, templates, texts")],
                    [T("Log Station", "Station Log"), T("journal des stations entendues", "log of the stations heard")],
                    [T("Dossier", "Folder"), T("ouvre le dossier des images reçues", "opens the received pictures folder")],
                    ["⚙", T("Assistant de réglage, Texte waterfall, Site web, Carte, Poste radio, Serveur, Sites des stations, "
                            "Mode d'emploi, Ma station, Mesurer la vitesse, Soutenir TxPix, Nouveautés, mise à jour…",
                            "Setup wizard, Waterfall text, Website, Map, Rig, Server, Station sites, User manual, My "
                            "station, Measure speed, Support TxPix, What's new, update…")],
                    [T("Mode réduit", "Compact mode"), T("fenêtre de 683 × 728 (chapitre 13)", "683 × 728 window (chapter 13)")]],
                   [32, 138]))
    s.append(Spacer(1, 6))
    s.append(KeepTogether([P(T("WAVE et Texte waterfall", "WAVE and Waterfall text"), "h2"),
                           Table([[img(K + "wave.jpg", 82, raw=True), img(K + "wft.jpg", 62, raw=True)]],
                                 colWidths=[88 * mm, 80 * mm])]))
    s.append(P(T("Texte waterfall : un texte ou une image dessinés par des tonalités, lisibles sur la cascade des autres "
                 "stations ; « Sauve » en WAV, qui peut devenir begin.wav.",
                 "Waterfall text: a text or picture drawn with tones, readable on the other stations' waterfalls; "
                 "\"Save\" as a WAV, which can become begin.wav.")))

    # ------------------------------------------------------------------ 8
    s.append(PageBreak())
    s.append(P(T("8. Stations en ligne, Rx OK, carte et sites", "8. Stations online, Rx OK, map and sites"), "h1"))
    s.append(P(T("Chaque TxPix ouvert se signale par Internet (indicatif, prénom, locator, fréquence, réception ou "
                 "émission) sur des serveurs MQTT publics. Réglages → « Internet : stations en ligne » pour couper ou "
                 "changer de serveur ; si le port 1883 est bloqué, TxPix essaie seul 8883, 8884 et 8000.",
                 "Each open TxPix announces itself over the Internet (callsign, first name, locator, frequency, "
                 "receive or transmit) on public MQTT servers. Settings → \"Internet: stations online\" to switch it "
                 "off or change server; if port 1883 is blocked, TxPix tries 8883, 8884 and 8000 by itself.")))
    s.append(table([[T("Liste Stations", "Stations list"), T("Signification", "Meaning")],
                    ["● F1ABL  7.058", T("station en ligne, avec SA fréquence", "station online, with ITS frequency")],
                    ["● DL6MKM * 7.058", T("en émission (en rouge) : seulement pendant que son poste émet",
                                            "transmitting (in red): only while its rig is on the air")],
                    ["○ OH2ABC 7.058 TXT", T("entendue par radio seulement ; grisée après 30 min",
                                             "heard by radio only; greyed after 30 min")],
                    ["IMG / TXT / OK", T("ce que vous avez reçu d'elle : image, message, Rx OK",
                                         "what you received from it: picture, message, Rx OK")]], [50, 120]))
    s.append(Spacer(1, 6))
    s.append(Table([[img(K + "tri.jpg", 70, raw=True),
                     P(T("Le petit bouton en haut de la liste <b>Stations</b> la trie par indicatif (<b>A-Z</b>) ou par "
                         "fréquence (<b>MHz</b>) : les stations d'une même bande se suivent. Le choix est gardé.",
                         "The small button at the top of the <b>Stations</b> list sorts it by callsign (<b>A-Z</b>) or by "
                         "frequency (<b>MHz</b>): the stations of the same band are listed together. The choice is kept."))]],
                   colWidths=[76 * mm, 94 * mm], style=[("VALIGN", (0, 0), (-1, -1), "MIDDLE")]))
    s.append(Spacer(1, 4))
    s += B(T(["Clic sur une station : son détail dans le Journal. Clic droit : carte, sites des stations, aller sur sa fréquence, vider la liste.",
              "Liste <b>Rx OK</b> : « M0GRY  -5 dB  Pete », en couleur selon le report, pour l'image que vous venez "
              "d'envoyer."],
             ["Click on a station: its details in the Event log. Right-click: map, station sites, go to its frequency, clear the list.",
              "<b>Rx OK</b> list: \"M0GRY  -5 dB  Pete\", coloured by report, for the picture you have just sent."]))
    s.append(P(T("Carte animée des Rx OK", "Animated Rx OK map"), "h2"))
    s.append(img(K + "carte.jpg", 125))
    s += B(T(["Bouton <b>Carte</b> au-dessus de la liste Rx OK : les liaisons se dessinent depuis votre station, puis "
              "un cercle pulse sur chaque station ; couleurs selon le S/N.",
              "Périodes <b>Dernière image</b> (par défaut), Dernière heure, Aujourd'hui, Tout ; cases « Stations en "
              "ligne » et « Stations entendues aussi » (décochées au départ) ; molette : zoom, glisser : déplacer, "
              "double-clic : toute la carte.",
              "<b>Coller en TX</b> : la carte animée devient un GIF animé dans l'onglet TX, prêt à émettre ; le GIF "
              "est aussi rangé dans le dossier <b>Cartes Rx OK</b>."],
             ["<b>Map</b> button above the Rx OK list: the links are drawn from your station, then a circle pulses on "
              "each station; colours by S/N.",
              "Periods <b>Last image</b> (default), Last hour, Today, All; \"Stations online\" and \"Heard stations "
              "too\" boxes (unticked at first); wheel: zoom, drag: move, double-click: whole map.",
              "<b>Paste to TX</b>: the animated map becomes an animated GIF in the TX tab, ready to send; the GIF is "
              "also kept in the <b>Cartes Rx OK</b> folder."]))
    s.append(P(T("Sites des stations", "Station sites"), "h2"))
    s.append(img(K + "sites.jpg", 120))
    s.append(P(T("⚙ → <b>Sites des stations…</b> : la dernière image reçue par TxPix chez chaque station qui publie "
                 "son site (Réglages → Site web), relue toutes les minutes, avec la distance. Clic : l'image en grand ; "
                 "« Ajouter une station… » pour en suivre une autre. Les images reçues par HFImage n'y sont pas mêlées. "
                 "La fenêtre se redimensionne : avec « Ajuster à la fenêtre », les vignettes grandissent ou "
                 "rapetissent pour toutes tenir ; sa taille et sa place sont gardées.",
                 "⚙ → <b>Station sites…</b>: the last picture received by TxPix at each station that publishes its "
                 "site (Settings → Website), read again every minute, with the distance. Click: the picture full "
                 "size; \"Add a station…\" to follow another one. Pictures received by HFImage are not mixed in. "
                 "The window can be resized: with \"Fit to window\", the thumbnails grow or shrink so that they all "
                 "fit; its size and position are kept.")))

    # ------------------------------------------------------------------ 9
    s.append(PageBreak())
    s.append(P(T("9. Messages texte et traduction", "9. Text messages and translation"), "h1"))
    s.append(img(K + "texte.jpg", 130, T("La fenêtre Envoi Texte : le message, puis qui l'a reçu.",
                                         "The Send Text window: the message, then who received it.")))
    s += B(T(["<b>Envoi Texte</b> : 65 caractères au plus, boutons <b>CQ</b> et <b>73</b> tout prêts. <b>Envoyer le "
              "texte seul</b> l'émet tout de suite (trame GMSK) ; « Inclure ce texte avec l'image » l'ajoute à la "
              "prochaine image.",
              "<b>Messages envoyés — reçus par</b> : les stations en TxPix 0.44 ou plus qui décodent votre message "
              "renvoient un <b>accusé par Internet</b> (✓ indicatif, report, heure). Double-clic : le message en entier.",
              "À l'envoi comme à la réception, l'onglet <b>Messages</b> s'ouvre et montre le message en entier (si "
              "une image arrive, 10 s après son affichage). Avec « Traduire les messages reçus », il est traduit dans "
              "la langue de votre TxPix (Google Traduction, puis MyMemory) : l'original reste, la traduction en bleu "
              "dessous. Les 200 derniers messages restent d'un lancement à l'autre ; <b>Effacer les messages</b> les "
              "efface.",
              "Message reçu : la fenêtre <b>Message reçu</b> s'ouvre (comme dans HFImage) : indicatif, heure, S/N, "
              "message et traduction, ◀ ▶ pour les messages précédents, cases « Ouvrir à chaque message reçu », "
              "« Bip », « Traduire ». <b>Répondre…</b> ouvre Envoi texte avec « F4EKQ de F4GOP : » déjà écrit ; "
              "aussi par clic droit sur un message reçu de l'onglet Messages.",
              "Un message peut faire <b>176 octets</b> (les lettres accentuées comptent pour 2) : au-delà de 65, il "
              "part en 2 à 4 trames à la suite (environ 6 s chacune) ; le compteur montre les octets, les trames et "
              "la durée. À la réception, les morceaux sont rassemblés ; un morceau perdu est remplacé par « […] ». "
              "Trop long, TxPix le refuse au lieu de le couper. Dans la fenêtre Envoi texte, clic droit sur un "
              "message envoyé : <b>Supprimer ce message</b> ; bouton <b>Tout effacer…</b>."],
             ["<b>Send Text</b>: 65 characters at most, ready-made <b>CQ</b> and <b>73</b> buttons. <b>Send text only</b> "
              "sends it straight away (GMSK frame); \"Include this text with the image\" adds it to the next picture.",
              "<b>Sent messages — received by</b>: stations running TxPix 0.44 or later that decode your message "
              "send back an <b>acknowledgement over the Internet</b> (✓ callsign, report, time). Double-click: the "
              "whole message.",
              "When sending and when receiving, the <b>Messages</b> tab opens and shows the whole message (if a "
              "picture is arriving, 10 s after it is shown). With \"Translate received messages\", it is translated "
              "into your TxPix language (Google Translate, then MyMemory): the original stays, the translation in "
              "blue below. The last 200 messages are kept from one start to the next; <b>Clear messages</b> deletes them.",
              "Message received: the <b>Message received</b> window opens (as in HFImage): callsign, time, S/N, "
              "message and translation, ◀ ▶ for earlier messages, \"Open on each received message\", \"Beep\", "
              "\"Translate\" boxes. <b>Reply…</b> opens Send Text with \"F4EKQ de F4GOP : \" already written; also by "
              "right-clicking a received message in the Messages tab.",
              "A message can be <b>176 bytes</b> long (accented letters count as 2): beyond 65, it goes out in 2 to "
              "4 frames in a row (about 6 s each); the counter shows the bytes, frames and duration. On reception "
              "the parts are put back together; a lost part is replaced by \"[…]\". If it is too long, TxPix refuses "
              "it instead of cutting it. In the Send Text window, right-click a sent message: <b>Delete this "
              "message</b>; <b>Clear all…</b> button."]))

    # ------------------------------------------------------------------ 10
    s.append(P(T("10. Site web / Digi-Sites", "10. Website / Digi-Sites"), "h1"))
    s.append(P(T("Comme HFImage et EasyPal : chaque image reçue peut être mise en ligne sur votre site sous le nom "
                 "<b>image1</b> (les précédentes glissent : image2, image3…), avec un bandeau indicatif, date UTC et "
                 "bande ; Digi-Sites lit image1. TxPix dépose aussi la dernière sous le nom <b>txpix1</b> : c'est elle "
                 "que montre « Sites des stations », sans mélange avec les images reçues par HFImage. Vos images émises "
                 "vont dans TX1.jpg … TX5.jpg, et la page txpix.html les montre. Réglages → « Site web / Digi-Sites… ».",
                 "Like HFImage and EasyPal: each received picture can be put on your web site as <b>image1</b> (older "
                 "ones move down: image2, image3…), with a banner showing callsign, UTC date and band; Digi-Sites reads "
                 "image1. TxPix also uploads the latest one as <b>txpix1</b>: that is the one \"Station sites\" shows, "
                 "without mixing in pictures received by HFImage. Your sent pictures go to TX1.jpg … TX5.jpg, shown by "
                 "the txpix.html page. Settings → \"Website / Digi-Sites…\".")))

    # ------------------------------------------------------------------ 11
    s.append(P(T("11. TxPix et HFImage ensemble", "11. TxPix and HFImage together"), "h1"))
    s.append(P(T("Les deux programmes peuvent rester ouverts en même temps sur le même poste :",
                 "Both programs can stay open at the same time on the same rig:")))
    s += B(T(["Dans HFImage : Réglages → Poste → « Partager le poste » (port 4532). HFImage garde le port COM.",
              "Dans TxPix : fenêtre Poste radio → <b>Utiliser le poste d'HFImage</b>. Si le port COM est déjà pris "
              "au lancement, TxPix passe tout seul par HFImage.",
              "Si HFImage est déjà en émission, TxPix attend qu'il ait fini avant de passer en émission.",
              "Serveur : même dossier possible ; TxPix range alors ses images dans un sous-dossier « txpix »."],
             ["In HFImage: Settings → Rig → \"Share the rig\" (port 4532). HFImage keeps the COM port.",
              "In TxPix: Rig window → <b>Use HFImage's rig</b>. If the COM port is already taken at start-up, TxPix "
              "goes through HFImage by itself.",
              "If HFImage is already transmitting, TxPix waits until it has finished before transmitting.",
              "Server: the same folder is possible; TxPix then keeps its pictures in a \"txpix\" sub-folder."]))
    s.append(img("../../images/txpix_et_hfimage.jpg", 95, T("TxPix et HFImage ouverts ensemble, le poste partagé "
                                                             "(capture de F4GOP).",
                                                             "TxPix and HFImage open together, sharing the rig "
                                                             "(screenshot by F4GOP).")))

    # ------------------------------------------------------------------ 12
    s.append(PageBreak())
    s.append(P(T("12. Coupe-QRM et simulation", "12. QRM cutter and simulation"), "h1"))
    s.append(P(T("Le <b>coupe-QRM</b> (Réglages → Carte son) mesure et soustrait les raies étroites qui tombent sur la "
                 "trame (porteuses, « birdies », CW) et efface tout ce qui est hors de la bande. Au banc d'essai (S/N "
                 "+3 dB) : porteuse 10 dB plus forte que le signal, 0 % → 95 % ; deux birdies, 0 % → 95 % ; CW, "
                 "10 % → 65 %. Sans QRM, il ne change rien. Le RTTY n'est pas amélioré.",
                 "The <b>QRM cutter</b> (Settings → Sound card) measures and subtracts the narrow lines that fall on "
                 "the frame (carriers, birdies, CW) and removes everything outside the band. On the test bench (S/N "
                 "+3 dB): carrier 10 dB stronger than the signal, 0 % → 95 %; two birdies, 0 % → 95 %; CW, 10 % → 65 %. "
                 "Without QRM it changes nothing. RTTY is not improved.")))
    s.append(img(K + "simulation.jpg", 140, T(
        "Onglet Simulation : la trame de l'image choisie passe dans un canal HF simulé (Bon, Moyen, Mauvais…).",
        "Simulation tab: the frame of the chosen picture goes through a simulated HF channel (Good, Moderate, Poor…)."),
        crop=(0, 0, 1240, 330)))

    s.append(P(T("13. Apparence, langues et fenêtre", "13. Appearance, languages and window"), "h1"))
    s += B(T(["<b>Apparence</b> (Réglages) : police, taille, gras, couleur du texte, ambiances d'HFImage, thème "
              "selon la saison, boutons arrondis ou en relief. TxPix se relance en 2 à 3 secondes.",
              "<b>Langues</b> : Français, English, Deutsch, Español, Italiano, chinois, Русский.",
              "<b>Taille de l'affichage</b> (Apparence) : Normale, Grande (115 %) ou Très grande (130 %) pour mieux "
              "lire ; textes, boutons et listes grandissent. Agrandissez aussi la fenêtre (ou plein écran).",
              "Séparateurs à faire glisser : largeur de la colonne de gauche, hauteur de la Réception, de la cascade, "
              "largeur Stations / Rx OK. « Disposition d'origine » remet tout comme au départ.",
              "Les fenêtres (carte, sites, poste…) sont gardées cachées une fois ouvertes : elles reviennent tout de "
              "suite. La croix demande « Fermer TxPix ? » ; pendant une émission, TxPix l'arrête et attend que le PTT "
              "soit relâché."],
             ["<b>Appearance</b> (Settings): font, size, bold, text colour, HFImage themes, seasonal theme, rounded "
              "or raised buttons. TxPix restarts in 2 to 3 seconds.",
              "<b>Languages</b>: Français, English, Deutsch, Español, Italiano, Chinese, Русский.",
              "<b>Display size</b> (Appearance): Normal, Large (115 %) or Very large (130 %) for easier reading; "
              "texts, buttons and lists get bigger. Also make the window larger (or full screen).",
              "Splitters to drag: width of the left column, height of the Reception panel and of the waterfall, "
              "width Stations / Rx OK. \"Default layout\" puts everything back.",
              "Windows (map, sites, rig…) are kept hidden once opened: they come back at once. The close button asks "
              "\"Close TxPix?\"; while transmitting, TxPix stops and waits for the PTT to be released."]))
    s.append(P(T("Mode réduit", "Compact mode"), "h2"))
    s.append(Table([[img(K + "reduit.jpg", 80, raw=True),
                     P(T("Bouton <b>Mode réduit</b> : TxPix tient dans une fenêtre de 683 × 728, la moitié d'un écran "
                         "de 1366 × 768, pour garder HFImage à côté. On y retrouve la Réception, la grille des boutons, "
                         "la cascade, l'image avec <b>RX | TX</b>, les listes Stations et Rx OK et le dernier message "
                         "(traduit). La barre entre l'image et les stations se fait glisser. Le clic droit, Ctrl+C et "
                         "Ctrl+V marchent comme en mode complet. <b>Mode complet</b> remet la grande fenêtre ; les deux "
                         "tailles sont gardées. Si la fenêtre ne tient pas dans l'écran (par exemple échelle Windows à "
                         "125 % ou 150 %), TxPix la rapetisse pour qu'elle tienne.",
                         "<b>Compact mode</b> button: TxPix fits in a 683 × 728 window, half of a 1366 × 768 screen, to "
                         "keep HFImage alongside. It keeps the Reception panel, the button grid, the waterfall, the "
                         "picture with <b>RX | TX</b>, the Stations and Rx OK lists and the last message (translated). "
                         "The bar between the picture and the stations can be dragged. Right-click, Ctrl+C and Ctrl+V "
                         "work as in full mode. <b>Full mode</b> brings back the large window; both sizes are kept. If the "
                         "window does not fit on the screen (for example Windows scale at 125 % or 150 %), TxPix makes "
                         "it smaller so that it fits."))]],
                   colWidths=[86 * mm, 84 * mm], style=[("VALIGN", (0, 0), (-1, -1), "TOP")]))

    # ------------------------------------------------------------------ 14
    s.append(PageBreak())
    s.append(P(T("14. Dépannage", "14. Troubleshooting"), "h1"))
    s.append(P(T("Le Journal et le Log", "The Event log and the Station log"), "h2"))
    s += B(T(["Onglet <b>Journal</b> : tout ce que fait TxPix (envoi, téléchargement, CAT, serveur…), avec les durées. "
              "C'est le premier endroit où regarder. Bouton <b>Effacer</b>.",
              "Onglet <b>Log</b> : les stations entendues, Rx OK, messages ; « Exporter (CSV)… ». <b>Effacer le log…</b> "
              "garde d'abord une copie dans le dossier <b>Sauvegardes du log</b>."],
             ["<b>Event log</b> tab: everything TxPix does (sending, download, CAT, server…), with durations. It is "
              "the first place to look. <b>Clear</b> button.",
              "<b>Station log</b> tab: stations heard, Rx OKs, messages; \"Export (CSV)…\". <b>Clear the log…</b> first "
              "keeps a copy in the <b>Sauvegardes du log</b> folder."]))
    s.append(P(T("Mesurer la vitesse", "Measure speed"), "h2"))
    s.append(Table([[img(K + "vitesse.jpg", 78, raw=True, crop=(0, 0, 640, 300)),
                     P(T("⚙ → <b>Mesurer la vitesse…</b> : pendant 20 s, servez-vous de TxPix normalement. Le rapport "
                         "montre le processeur utilisé, le décodeur (en marche puis en pause), le retard des clics et "
                         "ce qui prend du temps. <b>Copier le rapport</b>, puis collez-le dans un message à F4GOP si "
                         "TxPix vous semble lent.",
                         "⚙ → <b>Measure speed…</b>: for 20 s, use TxPix normally. The report shows the processor used, "
                         "the decoder (running then paused), the click delay and what takes time. <b>Copy report</b>, "
                         "then paste it into a message to F4GOP if TxPix seems slow to you."))]],
                   colWidths=[84 * mm, 86 * mm], style=[("VALIGN", (0, 0), (-1, -1), "TOP")]))
    s.append(P(T("Si TxPix se ferme tout seul", "If TxPix closes by itself"), "h2"))
    s += B(T(["TxPix écrit trois fichiers dans <b>Documents\\TxPix\\Diagnostic</b> : <b>TxPix_demarrage.txt</b> (chaque étape du "
              "lancement : la dernière ligne dit où il s'est arrêté), <b>TxPix_plantage.txt</b> (ce que faisait "
              "TxPix au moment du plantage) et <b>TxPix_journal.txt</b> (copie du Journal). Ils ne sont jamais "
              "envoyés seuls : joignez-les à un message à F4GOP.",
              "Certains pilotes audio (DAX de Flex, cartes virtuelles…) peuvent faire planter la bibliothèque du son. "
              "Après un tel plantage, TxPix essaie tout seul, au lancement suivant, trois versions de cette "
              "bibliothèque (A : MME + DirectSound + WASAPI, B : MME + WASAPI, C : MME seul) et garde celle qui "
              "marche. En dernier recours, il démarre sans son et le dit.",
              "Si TxPix se ferme pendant l'écoute ou l'émission, le lancement suivant démarre en sécurité : "
              "« Afficher tous les pilotes » décoché, pas d'écoute automatique, et un message l'explique. Une "
              "carte hors MME est d'abord essayée à part : si son pilote plante, elle est simplement refusée.",
              "Le plus simple : ⚙ → <b>Préparer un rapport pour F4GOP…</b>. TxPix met dans un seul fichier zip "
              "(dans Documents\\TxPix\\Diagnostic) un résumé du PC, les réglages <b>sans aucun mot de passe</b> et ces fichiers de "
              "diagnostic. <b>Écrire à F4GOP</b> prépare le message : il ne reste qu'à joindre le fichier."],
             ["TxPix writes three files in <b>Documents\\TxPix\\Diagnostic</b>: <b>TxPix_demarrage.txt</b> (each start-up step: the last "
              "line tells where it stopped), <b>TxPix_plantage.txt</b> (what TxPix was doing at the time of the "
              "crash) and <b>TxPix_journal.txt</b> (copy of the Event log). They are never sent by themselves: attach "
              "them to a message to F4GOP.",
              "Some audio drivers (Flex DAX, virtual cards…) can make the sound library crash. After such a crash, "
              "TxPix tries by itself, at the next start, three versions of that library (A: MME + DirectSound + "
              "WASAPI, B: MME + WASAPI, C: MME only) and keeps the one that works. As a last resort, it starts "
              "without sound and says so.",
              "If TxPix closes while listening or transmitting, the next start is a safe one: \"Show all drivers\" "
              "unticked, no automatic listening, and a message explains it. A device outside MME is first tested "
              "separately: if its driver crashes, the device is simply refused.",
              "The simplest way: ⚙ → <b>Prepare a report for F4GOP…</b>. TxPix puts into a single zip file (in "
              "Documents\\TxPix\\Diagnostic) a summary of the PC, the settings <b>without any password</b> and these diagnostic "
              "files. <b>Write to F4GOP</b> prepares the message: you only have to attach the file."]))
    s.append(P(T("Problèmes fréquents", "Common problems"), "h2"))
    s.append(table([[T("Problème", "Problem"), T("Cause probable", "Likely cause"), T("Solution", "Solution")],
                    [T("ÉMISSION refusée : serveur", "TRANSMIT refused: server"),
                     T("serveur hybride non réglé", "hybrid server not set"),
                     T("⚙ → Assistant de réglage, étape 4", "⚙ → Setup wizard, step 4")],
                    [T("« Tester le serveur » : lien public", "\"Test the server\": public link"),
                     T("le lien ne montre pas le dossier du FTP", "the link does not show the FTP folder"),
                     T("chapitre 4 ; ouvrir le lien dans un navigateur", "chapter 4; open the link in a browser")],
                    [T("Envoi FTP refusé", "FTP upload refused"),
                     T("identifiant ou mot de passe : majuscules / minuscules", "login or password: upper / lower case"),
                     T("les recopier exactement comme chez l'hébergeur", "copy them exactly as given by the host")],
                    [T("Trame décodée, image non téléchargée", "Frame decoded, picture not downloaded"),
                     T("pas d'Internet, ou lien public faux chez l'émetteur", "no Internet, or wrong public link at the sender"),
                     T("voir le Journal ; l'émetteur teste son serveur", "see the Event log; the sender tests the server")],
                    [T("Rien dans la cascade", "Nothing on the waterfall"), T("mauvaise entrée audio ou Écoute arrêtée",
                                                                              "wrong audio input or Receive off"),
                     T("Réglages → Carte son → Actualiser ; allumer Écoute", "Settings → Sound card → Refresh; switch Receive on")],
                    [T("Le poste ne passe pas en émission", "The rig does not transmit"), T("PTT, ou port COM pris par HFImage",
                                                                                            "PTT, or COM port taken by HFImage"),
                     T("Tester le PTT ; « Utiliser le poste d'HFImage »", "Test PTT; \"Use HFImage's rig\"")],
                    [T("Émission sans ALC ni puissance, son dans le PC", "Transmits with no ALC or power, sound in the PC"),
                     T("mauvaise sortie audio, ou « Son spatial » de Windows", "wrong audio output, or Windows \"Spatial sound\""),
                     T("Carte son → Sortie vers le poste ; Windows : désactiver le Son spatial",
                       "Sound card → Output to the radio; Windows: turn Spatial sound off")],
                    [T("Thetis, Flex : pas d'émission", "Thetis, Flex: no transmission"),
                     T("mauvais port de la paire virtuelle", "wrong port of the virtual pair"),
                     T("chapitre 5, « Postes SDR » ; Tester le CAT", "chapter 5, \"SDR rigs\"; Test CAT")],
                    [T("L'émission ne part pas", "Transmission does not start"),
                     T("« Attendre fréquence libre » : une station émet sur la bande", "\"Wait for clear frequency\": a station is transmitting on the band"),
                     T("attendre, ou ■ ARRÊTER et décocher la case", "wait, or ■ STOP and untick the box")],
                    [T("S-mètre différent du poste", "S-meter differs from the rig"), T("étalonnage", "calibration"),
                     T("Poste radio → Correction du S-mètre (dB)", "Rig → S-meter correction (dB)")],
                    [T("ALC qui bouge, signal large", "ALC moving, wide signal"), T("niveau trop fort", "level too high"),
                     T("baisser le niveau d'émission ; Tester la sortie (1 kHz)", "lower the TX level; Test output (1 kHz)")],
                    [T("Pas de stations en ligne", "No stations online"), T("case décochée ou port bloqué",
                                                                            "box unticked or port blocked"),
                     T("Réglages → Internet : stations en ligne ; voir le Journal", "Settings → Internet: stations online; see the Event log")],
                    [T("TxPix lent", "TxPix slow"), T("PC chargé, carte ouverte", "busy PC, map open"),
                     T("⚙ → Mesurer la vitesse, envoyer le rapport", "⚙ → Measure speed, send the report")],
                    [T("Pas de mise à jour proposée", "No update offered"), T("recherche coupée, ou programme dans Program Files",
                                                                              "check switched off, or program in Program Files"),
                     T("⚙ → Rechercher une mise à jour ; déplacer le dossier", "⚙ → Check for updates; move the folder")]],
                   [52, 56, 62]))
    s.append(Spacer(1, 8))
    s.append(P(T("Diagnostic : <b>TxPix_F4GOP.exe --selftest rapport.txt</b> (modem, carte son, images, interface, SSL).",
                 "Diagnostics: <b>TxPix_F4GOP.exe --selftest report.txt</b> (modem, sound card, pictures, interface, SSL).")))
    s.append(P(T("Crédits, licence et contact", "Credits, licence and contact"), "h2"))
    s.append(P(T("TxPix F4GOP — © 2026 Denis F4GOP — logiciel libre et gratuit sous licence <b>GNU GPL v3</b>. Poste radio et "
                 "envoi FTP : modules d'HFImage F4GOP. Émoticônes : Twemoji (© Twitter, Inc. et contributeurs, CC-BY 4.0). "
                 "Fond de carte : Natural Earth. Écrit par F4GOP avec l'aide de l'intelligence artificielle Claude (Anthropic).",
                 "TxPix F4GOP — © 2026 Denis F4GOP — free software under the <b>GNU GPL v3</b> licence. Rig control and FTP "
                 "upload: HFImage F4GOP modules. Emoji: Twemoji (© Twitter, Inc. and contributors, CC-BY 4.0). Map: "
                 "Natural Earth. Written by F4GOP with the help of the Claude artificial intelligence (Anthropic).")))
    s.append(P(T("TxPix est gratuit. Si vous souhaitez soutenir son développement : ⚙ → <b>Soutenir TxPix (don)…</b> "
                 "(paypal.me/F4GOP). Merci !",
                 "TxPix is free. If you would like to support its development: ⚙ → <b>Support TxPix (donation)…</b> "
                 "(paypal.me/F4GOP). Thank you!")))
    s.append(P("F4GOP — Denis — f4gop.denis@gmail.com<br/>%s<br/>73 !" % REPO))

    doc = Doc(out, pagesize=A4, leftMargin=20 * mm, rightMargin=20 * mm, topMargin=20 * mm, bottomMargin=18 * mm,
              title="TxPix F4GOP — " + title, author="F4GOP", subject="Version %s" % VERSION)
    doc.multiBuild(s, onFirstPage=cover, onLaterPages=deco)
    print(out, os.path.getsize(out) // 1024, "ko")


if __name__ == "__main__":
    for lg in ("fr", "en"):
        build(lg)
