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
    s += B(T(["Trame GMSK de <b>6,8 s</b> (dont 1,1 s de « trille » comme EZ Pix), 250 bauds, 1500 Hz, environ "
              "<b>260 Hz</b> de large : l'image peut être grande, l'émission reste courte.",
              "Le décodeur retrouve seul le signal jusqu'à ±190 Hz de la fréquence centrale.",
              "<b>Rx OK</b> renvoyé à l'émetteur (par radio et par Internet), avec le report en dB.",
              "<b>Stations TxPix en ligne</b>, <b>carte animée</b> des Rx OK, à envoyer en GIF.",
              "Image TX décorée à la souris : logo, images de correspondants, bulles, GIF animés, carte QSL.",
              "<b>Coupe-QRM</b> à la réception, <b>DATA auto</b>, poste piloté par CAT (Kenwood, Hamlib, FLRig, OmniRig, TCI).",
              "Messages texte traduits automatiquement, 7 langues, mise à jour automatique.",
              "Windows 10 / 11, Windows 7 / 8 et Linux ; logiciel libre et gratuit (GNU GPL v3)."],
             ["GMSK frame of <b>6.8 s</b> (including a 1.1 s EZ Pix-like \"trill\"), 250 baud, 1500 Hz, about "
              "<b>260 Hz</b> wide: the picture can be large, the transmission stays short.",
              "The decoder finds the signal by itself up to ±190 Hz from the centre frequency.",
              "<b>Rx OK</b> sent back to the sender (by radio and over the Internet), with the report in dB.",
              "<b>TxPix stations online</b>, <b>animated map</b> of Rx OKs, which can be sent as a GIF.",
              "TX picture decorated with the mouse: logo, pictures of other stations, bubbles, animated GIFs, QSL card.",
              "Receive <b>QRM cutter</b>, <b>DATA auto</b>, rig control by CAT (Kenwood, Hamlib, FLRig, OmniRig, TCI).",
              "Text messages translated automatically, 7 languages, automatic updates.",
              "Windows 10 / 11, Windows 7 / 8 and Linux; free software (GNU GPL v3)."]))
    s += tip(T("le mode hybride a besoin d'Internet des deux côtés et d'un espace web (FTP) chez l'émetteur. "
               "TxPix n'est pas compatible avec les trames d'EZ Pix : les deux stations doivent utiliser TxPix.",
               "hybrid mode needs the Internet on both sides and web space (FTP) at the sender. TxPix is not "
               "compatible with EZ Pix frames: both stations must use TxPix."), IMPORTANT)
    s.append(img(K + "principale.jpg", 170, T(
        "La fenêtre principale : Réception, grille des boutons, cascade, listes Stations et Rx OK à gauche ; "
        "l'image et les onglets à droite.",
        "The main window: Reception, button grid, waterfall, Stations and Rx OK lists on the left; the picture "
        "and the tabs on the right.")))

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
              "autre dossier. Si HFImage est installé, TxPix reprend ses réglages (poste, serveur, apparence, logo…)."],
             ["Unzip the <b>TxPix_F4GOP</b> folder wherever you like (Documents, Desktop, D:\\Radio…). Avoid "
              "\"C:\\Program Files\": TxPix could not update itself there.",
              "Run <b>TxPix_F4GOP.exe</b> (Linux: <b>TxPix_F4GOP</b>; <b>sh installer_menu.sh</b> adds it to the menu "
              "and the desktop). Keep the whole folder together: the program needs its <b>_internal</b> folder.",
              "Windows SmartScreen may show a warning: \"More info\", then \"Run anyway\".",
              "On first start, TxPix asks where to keep its files: <b>Documents\\TxPix</b> (recommended) or another "
              "folder. If HFImage is installed, TxPix takes over its settings (rig, server, appearance, logo…)."]))
    if fr:
        s.append(img("fr_dossier.jpg", 105, "Premier lancement : le dossier de TxPix."))
    s.append(P(T("Mise à jour automatique", "Automatic update"), "h2"))
    s.append(P(T("Au lancement, TxPix regarde sur GitHub s'il existe une nouvelle version. Si oui, un bandeau orange "
                 "l'annonce : <b>Mettre à jour</b> la télécharge, la vérifie (taille et empreinte SHA-256), ferme TxPix, "
                 "remplace le programme et le relance. <b>Nouveautés</b> montre ce qui change ; <b>Plus tard</b> ne la "
                 "propose plus jusqu'à la suivante. Aussi : roue crantée ⚙ → « Rechercher une mise à jour ».",
                 "At start-up, TxPix checks GitHub for a new version. If there is one, an orange banner says so: "
                 "<b>Update</b> downloads it, checks it (size and SHA-256 fingerprint), closes TxPix, replaces the "
                 "program and starts it again. <b>What's new</b> shows the changes; <b>Later</b> skips it until the "
                 "next one. Also: gear wheel ⚙ → \"Check for updates\".")))
    s.append(img(K + "bandeau.jpg", 170, T("Le bandeau de mise à jour.", "The update banner."), crop=(0, 40, 1600, 110)))

    # ------------------------------------------------------------------ 3
    s.append(PageBreak())
    s.append(P(T("3. Premier réglage", "3. First settings"), "h1"))
    s.append(P(T("Onglet <b>Réglages</b>. Les cadres Réglages et Simulation se dessinent au premier clic.",
                 "<b>Settings</b> tab. The Settings and Simulation tabs are drawn the first time you open them.")))
    s.append(img(K + "reglages1.jpg", 170, T("Réglages : Station, Carte son, Poste radio, Serveur hybride, Apparence.",
                                              "Settings: Station, Sound card, Rig, Hybrid server, Appearance.")))
    s.append(P(T("Station", "Station"), "h2"))
    s += B(T(["<b>Indicatif</b> et <b>Prénom</b> (le prénom s'affiche dans la liste Rx OK des autres stations).",
              "<b>Locator</b> : il part dans les trames d'image et de Rx OK, pour la carte.",
              "<b>Fréquence centrale</b> : 1500 Hz par défaut (la même chez tout le monde).",
              "Qualité JPEG, annonce répétée 1×, 2× ou 3×, contraste de la cascade, « Disposition d'origine ».",
              "« Traduire les messages reçus », « Demander avant de fermer »."],
             ["<b>Callsign</b> and <b>First name</b> (the name shows in other stations' Rx OK list).",
              "<b>Locator</b>: it goes in the picture and Rx OK frames, for the map.",
              "<b>Centre frequency</b>: 1500 Hz by default (the same for everybody).",
              "JPEG quality, announcement repeated 1×, 2× or 3×, waterfall contrast, \"Default layout\".",
              "\"Translate received messages\", \"Ask before closing\"."]))
    s.append(P(T("Carte son", "Sound card"), "h2"))
    s += B(T(["Kenwood (TS-590, TS-890, TS-990…) : sortie « Haut-parleurs (USB Audio CODEC) » et entrée "
              "« Microphone (USB Audio CODEC) », de préférence en [MME].",
              "<b>Niveau d'émission</b> : réglez-le pour que l'ALC du poste ne bouge pas.",
              "<b>Actualiser</b> relit les cartes son (câble USB branché après l'ouverture de TxPix) ; "
              "<b>Tester la sortie (1 kHz)</b> envoie 2 s de tonalité au poste sans passer en émission.",
              "<b>Coupe-QRM à la réception</b> (chapitre 9), écoute automatique au lancement, Rx OK automatique."],
             ["Kenwood (TS-590, TS-890, TS-990…): output \"Speakers (USB Audio CODEC)\" and input "
              "\"Microphone (USB Audio CODEC)\", preferably [MME].",
              "<b>TX level</b>: set it so that the rig's ALC does not move.",
              "<b>Refresh</b> reads the sound cards again (USB cable plugged in after TxPix was opened); "
              "<b>Test output (1 kHz)</b> sends a 2 s tone to the rig without transmitting.",
              "<b>Receive QRM cutter</b> (chapter 9), listen at start-up, automatic Rx OK."]))
    s.append(P(T("Poste radio (CAT / PTT)", "Rig control (CAT / PTT)"), "h2"))
    s.append(P(T("Mêmes réglages qu'HFImage : Kenwood en direct, plus de 300 postes par Hamlib, FLRig, OmniRig, TCI, "
                 "commandes personnalisées ; PTT par VOX, CAT, DTR ou RTS. Le bouton <b>DATA auto</b> (à côté de la "
                 "fréquence) passe le poste de LSB à LSB-DATA (ou USB à USB-DATA) juste avant chaque émission, puis "
                 "le remet comme avant.",
                 "Same settings as HFImage: Kenwood directly, over 300 rigs via Hamlib, FLRig, OmniRig, TCI, custom "
                 "commands; PTT by VOX, CAT, DTR or RTS. The <b>DATA auto</b> button (next to the frequency) switches "
                 "the rig from LSB to LSB-DATA (or USB to USB-DATA) just before each transmission, then back.")))
    s.append(P(T("Serveur hybride (FTP)", "Hybrid server (FTP)"), "h2"))
    s.append(P(T("Indispensable pour envoyer des images : serveur FTP, identifiant, mot de passe, dossier et "
                 "<b>lien public</b> du dossier (par exemple ftp.qsl.net et https://www.qsl.net/votre-indicatif/). "
                 "TxPix range ses images dans un sous-dossier « txpix ». <b>Tester le serveur</b> dépose un petit fichier "
                 "et vérifie qu'on le relit par le lien public.",
                 "Required to send pictures: FTP server, login, password, folder and the folder's <b>public link</b> "
                 "(for example ftp.qsl.net and https://www.qsl.net/your-call/). TxPix keeps its pictures in a \"txpix\" "
                 "sub-folder. <b>Test the server</b> uploads a small file and checks it can be read back through the "
                 "public link.")))
    s.append(img(K + "reglages2.jpg", 160, T(
        "Réglages, plus bas : Site web / Digi-Sites, stations en ligne, dossier de TxPix et mises à jour.",
        "Settings, further down: Website / Digi-Sites, stations online, TxPix folder and updates.")))

    # ------------------------------------------------------------------ 4
    s.append(PageBreak())
    s.append(P(T("4. Recevoir des images", "4. Receiving pictures"), "h1"))
    s += N(T(["Mettez le poste sur la fréquence de trafic (par exemple 7,058 MHz en LSB) et allumez <b>Écoute</b>.",
              "La cascade défile de haut en bas ; une trame TxPix y fait un trait d'environ 260 Hz de large, "
              "précédé de la trille.",
              "Les voyants s'allument l'un après l'autre : <b>Signal</b>, <b>Sync</b>, <b>Trame</b>, "
              "<b>Téléch.</b> (téléchargement), <b>Image</b>.",
              "L'image est téléchargée, vérifiée (taille et CRC32), affichée en grand et rangée dans "
              "Documents\\TxPix\\Images reçues.",
              "Elle prévient aussitôt l'émetteur par Internet (Rx OK) ; <b>Envoyer Rx OK</b> le confirme aussi par radio."],
             ["Tune the rig to the operating frequency (for example 7.058 MHz LSB) and switch <b>Receive</b> on.",
              "The waterfall scrolls downwards; a TxPix frame draws a trace about 260 Hz wide, after the trill.",
              "The lights come on one after the other: <b>Signal</b>, <b>Sync</b>, <b>Frame</b>, <b>Downl.</b> (download), "
              "<b>Image</b>.",
              "The picture is downloaded, checked (size and CRC32), shown full size and saved in "
              "Documents\\TxPix\\Images reçues.",
              "It tells the sender straight away over the Internet (Rx OK); <b>Send Rx OK</b> also confirms it by radio."]))
    s.append(P(T("La fenêtre Réception", "The Reception panel"), "h2"))
    s.append(P(T("S-mètre (lu par CAT), niveau d'entrée, S/N, tableau TX / RX (mode, largeur, débit, taille, écart "
                 "de fréquence, transfert) et vignette avec l'indicatif du correspondant. La barre sous la fenêtre "
                 "règle sa hauteur : la vignette grandit avec.",
                 "S-meter (read by CAT), input level, S/N, TX / RX table (mode, width, rate, size, frequency offset, "
                 "transfer) and thumbnail with the other station's callsign. The bar under the panel sets its height: "
                 "the thumbnail grows with it.")))
    s.append(P(T("30 dernières RX", "Last 30 RX"), "h2"))
    s.append(img(K + "galerie.jpg", 150))
    s += B(T(["Clic : l'image en grand. Clic droit : <b>Renvoyer cette image en TX</b> (elle repart entière sous votre "
              "indicatif), <b>Répondre avec cette image</b> (incrustée dans la vôtre), <b>Ajouter cette image à mon "
              "image TX</b>, Afficher.",
              "« 30 dernières TX » : clic droit → Renvoyer cette image en TX (une station l'a ratée), Afficher."],
             ["Click: the picture full size. Right-click: <b>Resend this image (TX)</b> (it goes out whole under your "
              "callsign), <b>Reply with this image</b> (inset in yours), <b>Add this image to my TX image</b>, Show.",
              "\"Last 30 TX\": right-click → Resend this image (TX) (a station missed it), Show."]))

    # ------------------------------------------------------------------ 5
    s.append(PageBreak())
    s.append(P(T("5. Envoyer une image", "5. Sending a picture"), "h1"))
    s.append(img(K + "tx.jpg", 170, T("Onglet TX : l'image prête à partir.", "TX tab: the picture ready to go.")))
    s += N(T(["Choisissez l'image : bouton <b>Image…</b>, clic sur l'aperçu vide, clic droit → <b>Coller l'image "
              "(Ctrl+V)</b>, ou une image de « 30 dernières RX / TX ». Taille : Originale, 1920 … 640 px.",
              "Décorez-la si vous voulez (ci-dessous), puis cliquez <b>ÉMISSION</b>.",
              "TxPix dépose l'image sur votre serveur, vérifie son lien public, puis émet la trame GMSK (6,8 s). "
              "Le journal suit chaque étape."],
             ["Choose the picture: <b>Image…</b> button, click on the empty preview, right-click → <b>Paste image "
              "(Ctrl+V)</b>, or a picture from \"Last 30 RX / TX\". Size: Original, 1920 … 640 px.",
              "Decorate it if you like (below), then click <b>TRANSMIT</b>.",
              "TxPix uploads the picture to your server, checks its public link, then sends the GMSK frame (6.8 s). "
              "The event log follows each step."]))
    s += tip(T("« Attendre fréquence libre » (sous la grille) retarde l'émission tant que la fréquence est occupée "
               "(2 minutes au plus).",
               "\"Wait for clear frequency\" (under the grid) delays the transmission while the frequency is "
               "busy (2 minutes at most)."), TIP)
    s.append(P(T("Décorer l'image à la souris", "Decorating the picture with the mouse"), "h2"))
    s += B(T(["Clic sur un logo, une image incrustée ou une bulle : il est choisi (cadre jaune) ; glisser pour le "
              "placer, molette pour la taille, Maj + molette pour tourner, Suppr pour l'enlever, double-clic sur un "
              "texte pour le modifier ; clic droit : menu complet.",
              "<b>Image du correspondant</b> + « … » : jusqu'à 8 images incrustées, forme, perspective, légende "
              "« de F5XYZ — -7 dB ».",
              "<b>Logo</b> : votre logo (un PNG à fond transparent est posé sans cadre).",
              "<b>Bulles…</b> : parole, pensée, cri, cartouche, néon, bandeau défilant, émoticônes ; animées, "
              "l'image part en GIF animé (2 Mo au plus).",
              "<b>Txt inclus</b> : le texte de « Envoi Texte » en bandeau sur l'image.",
              "Les <b>GIF animés</b> partent toujours animés."],
             ["Click on a logo, inset picture or bubble: it is selected (yellow frame); drag to move it, wheel for "
              "the size, Shift + wheel to rotate, Del to remove, double-click a text to edit it; right-click: "
              "full menu.",
              "<b>Correspondent's image</b> + \"…\": up to 8 inset pictures, shape, perspective, caption "
              "\"from F5XYZ — -7 dB\".",
              "<b>Logo</b>: your logo (a PNG with a transparent background is placed without a frame).",
              "<b>Bubbles…</b>: speech, thought, shout, cartouche, neon, scrolling banner, emoji; when animated, the "
              "picture goes out as an animated GIF (2 MB at most).",
              "<b>Incl. text</b>: the text of \"Send Text\" as a banner on the picture.",
              "<b>Animated GIFs</b> always go out animated."]))
    s.append(P(T("Les autres boutons", "The other buttons"), "h2"))
    s.append(table([[T("Bouton", "Button"), T("Rôle", "What it does")],
                    [T("Accord", "Tune"), T("porteuse de 3 s à la fréquence centrale (boîte d'accord, ALC)",
                                            "3 s carrier on the centre frequency (tuner, ALC)")],
                    ["ID", T("votre indicatif en CW (20 mots/min)", "your callsign in CW (20 wpm)")],
                    [T("Envoi Texte", "Send Text"), T("message texte par radio (chapitre 7)", "text message by radio (chapter 7)")],
                    ["WAVE", T("fichiers WAV : begin.wav avant chaque émission, end.wav après, enregistrement du son reçu",
                               "WAV files: begin.wav before each transmission, end.wav after, recording of received audio")],
                    ["IMG/QSL", T("carte QSL : style, cadres, modèles, textes", "QSL card: style, frames, templates, texts")],
                    [T("Log Station", "Station Log"), T("journal des stations entendues", "log of the stations heard")],
                    [T("Dossier", "Folder"), T("ouvre le dossier des images reçues", "opens the received pictures folder")],
                    ["⚙", T("Texte waterfall, Site web, Carte, Poste radio, Serveur, Apparence, Mode d'emploi, mise à jour…",
                            "Waterfall text, Website, Map, Rig, Server, Appearance, User manual, update…")]], [32, 138]))
    s.append(Spacer(1, 6))
    s.append(KeepTogether([P(T("WAVE et Texte waterfall", "WAVE and Waterfall text"), "h2"),
                           Table([[img(K + "wave.jpg", 82, raw=True), img(K + "wft.jpg", 66, raw=True)]],
                                 colWidths=[88 * mm, 80 * mm])]))
    s.append(P(T("Texte waterfall : un texte ou une image dessinés par des tonalités, lisibles sur la cascade des autres "
                 "stations ; « Sauve » en WAV, qui peut devenir begin.wav.",
                 "Waterfall text: a text or picture drawn with tones, readable on the other stations' waterfalls; "
                 "\"Save\" as a WAV, which can become begin.wav.")))

    # ------------------------------------------------------------------ 6
    s.append(PageBreak())
    s.append(P(T("6. Stations en ligne, Rx OK et carte", "6. Stations online, Rx OK and map"), "h1"))
    s.append(P(T("Chaque TxPix ouvert se signale par Internet (indicatif, prénom, locator, fréquence, réception ou "
                 "émission) sur des serveurs MQTT publics. Réglages → « Internet : stations en ligne » pour couper ou "
                 "changer de serveur ; si le port 1883 est bloqué, TxPix essaie seul 8883, 8884 et 8000.",
                 "Each open TxPix announces itself over the Internet (callsign, first name, locator, frequency, "
                 "receive or transmit) on public MQTT servers. Settings → \"Internet: stations online\" to switch it "
                 "off or change server; if port 1883 is blocked, TxPix tries 8883, 8884 and 8000 by itself.")))
    s.append(table([[T("Liste Stations", "Stations list"), T("Signification", "Meaning")],
                    ["● F1ABL  7.058", T("station en ligne, avec SA fréquence", "station online, with ITS frequency")],
                    ["● DL6MKM * 7.058", T("en émission (en rouge)", "transmitting (in red)")],
                    ["○ OH2ABC 7.058 TXT", T("entendue par radio seulement ; grisée après 30 min",
                                             "heard by radio only; greyed after 30 min")],
                    ["IMG / TXT / OK", T("ce que vous avez reçu d'elle : image, message, Rx OK",
                                         "what you received from it: picture, message, Rx OK")]], [50, 120]))
    s.append(Spacer(1, 6))
    s += B(T(["Clic sur une station : son détail dans le Journal (prénom, fréquence, locator, heure, S/N, "
              "« a reçu votre image »).",
              "Liste <b>Rx OK</b> : « M0GRY  -5 dB  Pete », en couleur selon le report.",
              "Voyant « 6 en ligne » en haut de la fenêtre."],
             ["Click on a station: its details in the Event log (name, frequency, locator, time, S/N, "
              "\"received your picture\").",
              "<b>Rx OK</b> list: \"M0GRY  -5 dB  Pete\", coloured by report.",
              "\"6 online\" light at the top of the window."]))
    s.append(P(T("Carte animée des Rx OK", "Animated Rx OK map"), "h2"))
    s.append(img(K + "carte.jpg", 160))
    s += B(T(["Bouton <b>Carte</b> au-dessus de la liste Rx OK : les liaisons se dessinent depuis votre station, puis "
              "un cercle pulse sur chaque station ; couleurs selon le S/N.",
              "Périodes Dernière heure / Aujourd'hui / Tout ; cases « Stations en ligne » et « Stations entendues "
              "aussi » ; molette : zoom, glisser : déplacer, double-clic : toute la carte.",
              "<b>Coller en TX</b> : la carte animée devient un GIF animé dans l'onglet TX, prêt à émettre "
              "(environ 240 ko pour 8 stations ; réduisez la fenêtre pour un GIF plus léger)."],
             ["<b>Map</b> button above the Rx OK list: the links are drawn from your station, then a circle pulses on "
              "each station; colours by S/N.",
              "Periods Last hour / Today / All; \"Stations online\" and \"Heard stations too\" boxes; wheel: zoom, "
              "drag: move, double-click: whole map.",
              "<b>Paste to TX</b>: the animated map becomes an animated GIF in the TX tab, ready to send (about "
              "240 KB for 8 stations; make the window smaller for a lighter GIF)."]))

    # ------------------------------------------------------------------ 7
    s.append(PageBreak())
    s.append(P(T("7. Messages et traduction", "7. Messages and translation"), "h1"))
    s.append(P(T("<b>Envoi Texte</b> envoie un court message par radio (trame GMSK). À la réception, il s'affiche dans "
                 "l'onglet Messages ; avec « Traduire les messages reçus », il est traduit dans la langue de votre "
                 "TxPix (Google Traduction, puis MyMemory, par Internet) : l'original reste affiché, la traduction en "
                 "bleu dessous.",
                 "<b>Send Text</b> sends a short message by radio (GMSK frame). On reception it shows in the Messages "
                 "tab; with \"Translate received messages\", it is translated into your TxPix language (Google "
                 "Translate, then MyMemory, over the Internet): the original stays, the translation in blue below.")))
    s.append(P(T("8. Site web / Digi-Sites", "8. Website / Digi-Sites"), "h1"))
    s.append(P(T("Comme HFImage et EasyPal : chaque image reçue peut être mise en ligne sur votre site sous le nom "
                 "<b>image1</b> (les précédentes glissent : image2, image3…), avec un bandeau indicatif, date UTC et "
                 "bande. Vos images émises vont dans TX1.jpg … TX5.jpg, et la page txpix.html les montre. Adresse à "
                 "donner à Digi-Sites : &lt;lien public du dossier&gt;/image1. Réglages → « Site web / Digi-Sites… ».",
                 "Like HFImage and EasyPal: each received picture can be put on your web site as <b>image1</b> (older "
                 "ones move down: image2, image3…), with a banner showing callsign, UTC date and band. Your sent "
                 "pictures go to TX1.jpg … TX5.jpg, shown by the txpix.html page. Address for Digi-Sites: "
                 "&lt;public folder link&gt;/image1. Settings → \"Website / Digi-Sites…\".")))

    # ------------------------------------------------------------------ 9
    s.append(P(T("9. Coupe-QRM et simulation", "9. QRM cutter and simulation"), "h1"))
    s.append(P(T("Le <b>coupe-QRM</b> (Réglages → Carte son) mesure et soustrait les raies étroites qui tombent sur la "
                 "trame (porteuses, « birdies », CW) et efface tout ce qui est hors de la bande. Au banc d'essai (S/N "
                 "+3 dB) : porteuse 10 dB plus forte que le signal, 0 % → 95 % ; deux birdies, 0 % → 95 % ; CW, "
                 "10 % → 65 %. Sans QRM, il ne change rien. Le RTTY n'est pas amélioré.",
                 "The <b>QRM cutter</b> (Settings → Sound card) measures and subtracts the narrow lines that fall on "
                 "the frame (carriers, birdies, CW) and removes everything outside the band. On the test bench (S/N "
                 "+3 dB): carrier 10 dB stronger than the signal, 0 % → 95 %; two birdies, 0 % → 95 %; CW, 10 % → 65 %. "
                 "Without QRM it changes nothing. RTTY is not improved.")))
    s.append(img(K + "simulation.jpg", 150, T(
        "Onglet Simulation : la trame de l'image choisie passe dans un canal HF simulé (Bon, Moyen, Mauvais…).",
        "Simulation tab: the frame of the chosen picture goes through a simulated HF channel (Good, Moderate, Poor…)."),
        crop=(0, 0, 1240, 330)))

    # ------------------------------------------------------------------ 10
    s.append(PageBreak())
    s.append(P(T("10. Apparence, langues et fenêtre", "10. Appearance, languages and window"), "h1"))
    s += B(T(["<b>Apparence</b> (Réglages) : police, taille, gras, couleur du texte, ambiances d'HFImage, thème "
              "selon la saison, boutons arrondis ou en relief. TxPix se relance en 2 à 3 secondes.",
              "<b>Langues</b> : Français, English, Deutsch, Español, Italiano, chinois, Русский.",
              "Séparateurs à faire glisser : largeur de la colonne de gauche, hauteur de la Réception, de la cascade, "
              "largeur Stations / Rx OK. « Disposition d'origine » remet tout comme au départ.",
              "La croix demande « Fermer TxPix ? » ; pendant une émission, TxPix l'arrête et attend que le PTT soit "
              "relâché."],
             ["<b>Appearance</b> (Settings): font, size, bold, text colour, HFImage themes, seasonal theme, rounded "
              "or raised buttons. TxPix restarts in 2 to 3 seconds.",
              "<b>Languages</b>: Français, English, Deutsch, Español, Italiano, Chinese, Русский.",
              "Splitters to drag: width of the left column, height of the Reception panel and of the waterfall, "
              "width Stations / Rx OK. \"Default layout\" puts everything back.",
              "The close button asks \"Close TxPix?\"; while transmitting, TxPix stops and waits for the PTT to be "
              "released."]))

    s.append(P(T("11. Problèmes fréquents", "11. Common problems"), "h1"))
    s.append(table([[T("Problème", "Problem"), T("Cause probable", "Likely cause"), T("Solution", "Solution")],
                    [T("ÉMISSION refusée : serveur", "TRANSMIT refused: server"),
                     T("serveur hybride non réglé", "hybrid server not set"),
                     T("Réglages → Serveur hybride → Tester le serveur", "Settings → Hybrid server → Test the server")],
                    [T("Trame décodée, image non téléchargée", "Frame decoded, picture not downloaded"),
                     T("pas d'Internet, ou lien public faux chez l'émetteur", "no Internet, or wrong public link at the sender"),
                     T("voir le Journal ; l'émetteur teste son serveur", "see the Event log; the sender tests the server")],
                    [T("Rien dans la cascade", "Nothing on the waterfall"), T("mauvaise entrée audio ou Écoute arrêtée",
                                                                              "wrong audio input or Receive off"),
                     T("Réglages → Carte son → Actualiser ; allumer Écoute", "Settings → Sound card → Refresh; switch Receive on")],
                    [T("Le poste ne passe pas en émission", "The rig does not transmit"), T("PTT", "PTT"),
                     T("Réglages → Poste radio ; VOX : niveau d'émission", "Settings → Rig; VOX: TX level")],
                    [T("ALC qui bouge, signal large", "ALC moving, wide signal"), T("niveau trop fort", "level too high"),
                     T("baisser le niveau d'émission ; Tester la sortie (1 kHz)", "lower the TX level; Test output (1 kHz)")],
                    [T("Pas de stations en ligne", "No stations online"), T("case décochée ou port bloqué",
                                                                            "box unticked or port blocked"),
                     T("Réglages → Internet : stations en ligne ; voir le Journal", "Settings → Internet: stations online; see the Event log")],
                    [T("Pas de mise à jour proposée", "No update offered"), T("recherche coupée, ou programme dans Program Files",
                                                                              "check switched off, or program in Program Files"),
                     T("⚙ → Rechercher une mise à jour ; déplacer le dossier", "⚙ → Check for updates; move the folder")]],
                   [52, 52, 66]))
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
    s.append(P("F4GOP — Denis — f4gop.denis@gmail.com<br/>%s<br/>73 !" % REPO))

    doc = Doc(out, pagesize=A4, leftMargin=20 * mm, rightMargin=20 * mm, topMargin=20 * mm, bottomMargin=18 * mm,
              title="TxPix F4GOP — " + title, author="F4GOP", subject="Version %s" % VERSION)
    doc.multiBuild(s, onFirstPage=cover, onLaterPages=deco)
    print(out, os.path.getsize(out) // 1024, "ko")


if __name__ == "__main__":
    for lg in ("fr", "en"):
        build(lg)
