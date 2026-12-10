<a href="docs/images/affiche_txpix.jpg"><img src="docs/images/affiche_txpix.jpg" width="100%" alt="Affiche TxPix de F4GOP"></a>

# <img src="docs/images/icone.png" width="64" align="center"> TxPix F4GOP

**Images HF en mode hybride, façon EZ Pix : l'image passe par Internet, une courte trame GMSK l'annonce sur l'air.**
Programme de F4GOP (Denis, IN98QR) pour Windows et Linux : vous déposez votre image sur votre site, TxPix l'annonce en 6,5 s sur la fréquence avec un signal étroit de 260 Hz, et les stations qui décodent l'annonce téléchargent l'image, la vérifient et vous renvoient un **Rx OK**.

![Fenêtre principale](docs/images/fenetre_principale.jpg)

## Téléchargement

👉 **[Dernière version : TxPix_F4GOP_Windows.zip](https://github.com/Motards14/txpix_f4gop/releases/latest/download/TxPix_F4GOP_Windows.zip)**

- Rien à installer (Windows 10 / 11, 64 bits) : décompressez le dossier `TxPix_F4GOP` où vous voulez (Documents, Bureau, `D:\Radio`…), mais pas dans `C:\Program Files`, puis lancez **TxPix_F4GOP.exe**.
- **Windows 7 ou 8 (64 bits)** : prenez **[TxPix_F4GOP_Win7.zip](https://github.com/Motards14/txpix_f4gop/releases/latest/download/TxPix_F4GOP_Win7.zip)**. Même programme, compilé avec Python 3.8 ; il se met à jour avec sa propre version Windows 7. Windows 7 doit avoir le Service Pack 1 et la mise à jour KB2533623 (présente si Windows Update a été fait).
- Au premier lancement, Windows SmartScreen peut afficher un avertissement : cliquez sur « Informations complémentaires », puis « Exécuter quand même ».
- **Linux 64 bits** (Ubuntu 22.04+, Debian 12, Mint 21…) : prenez **[TxPix_F4GOP_Linux.tar.gz](https://github.com/Motards14/txpix_f4gop/releases/latest/download/TxPix_F4GOP_Linux.tar.gz)**, ouvrez l'archive et lancez **TxPix_F4GOP** (`sh installer_menu.sh` l'ajoute au menu). Pour les ports série : `sudo usermod -aG dialout $USER` puis reconnexion. OmniRig n'existe que sous Windows.
- Au premier lancement, choisissez où TxPix range ses fichiers : **Documents\TxPix** (conseillé) ou un autre dossier.
- Ensuite, le programme **se met à jour tout seul** : un bandeau apparaît quand une nouvelle version est publiée, un clic suffit.
- Toutes les versions et leurs nouveautés : **[page des versions](https://github.com/Motards14/txpix_f4gop/releases)**.

## L'affiche de F5PTY

Ivan **F5PTY** fait connaître TxPix et le propose aussi au téléchargement sur son site, rubrique Téléchargements. Merci à lui !

<a href="docs/images/affiche_f5pty.jpg"><img src="docs/images/affiche_f5pty.jpg" width="520" alt="Affiche TxPix par F5PTY : fréquence de rendez-vous 7,058 MHz LSB"></a>

## Soutenir TxPix / Support TxPix

TxPix est **gratuit** et le restera. Si le programme vous plaît et que vous voulez soutenir son développement, un don est possible par PayPal :
👉 **[paypal.me/F4GOP](https://www.paypal.com/paypalme/F4GOP)**

*TxPix is **free** and will stay free. If you enjoy it and wish to support its development, you can make a donation with PayPal:* 👉 **[paypal.me/F4GOP](https://www.paypal.com/paypalme/F4GOP)**

Merci ! / Thank you! — 73, Denis F4GOP

## Ce que fait le programme

### Images
- **Mode hybride** : l'image est déposée par FTP sur votre site et vérifiée par son lien public, puis une trame **GMSK de 6,5 s** part sur l'air (250 bauds, 1500 Hz, environ **260 Hz de large**, courte trille façon EZ Pix ; depuis la 0.46, code correcteur renforcé : environ 2 dB de mieux) : indicatif, taille, CRC32, date, dossier de l'image et locator.
- Images **de toute taille**, GIF animés compris : la radio ne transporte que l'annonce.
- À la réception, l'image est téléchargée et **vérifiée** (taille + CRC32) : c'est exactement l'image envoyée, ou rien.
- **Rx OK** renvoyé à l'émetteur par Internet, et aussi par radio si vous le voulez.
- **Carte animée des Rx OK** : d'origine, les stations qui ont décodé votre dernière image, avec leur S/N. Le bouton **« Coller en TX »** en fait un GIF animé à renvoyer.
- **30 dernières RX / 30 dernières TX** : renvoyer une image, répondre avec, l'ajouter à votre image, la supprimer ou vider la liste.
- Image du correspondant incrustée, logo, bulles et émoticônes animées, carte QSL, texte waterfall, fichiers WAVE d'ouverture et de fin.

### Trafic
- **Stations en ligne** (serveur MQTT public) et **stations entendues** par radio, avec prénom, fréquence et S/N ; clic droit pour aller sur leur fréquence.
- **Sites des stations** : la dernière image reçue par chaque station TxPix, relue toutes les minutes, avec la distance.
- **Messages texte**, traduits automatiquement à la réception.
- **Coupe-QRM** à la réception : porteuses, CW, RTTY et BLU voisines effacées avant le décodeur.
- **Attendre fréquence libre** avant d'émettre ; **« En écoute depuis… »** pour voir que la réception continue.
- **Site web / Digi-Sites** : vos images reçues mises en ligne, comme EasyPal.

### Station
- Poste par CAT, comme WSJT-X : **Kenwood en direct** (TS-990S, TS-890S…), Hamlib, OmniRig, FLRig, TCI ; **DATA auto** (passage en LSB-DATA / USB-DATA juste avant d'émettre).
- **Poste partagé avec HFImage** : si HFImage tient déjà le port COM, TxPix passe par lui tout seul.
- Cartes son sans doublons (MME, conseillé pour les Kenwood), **Tester la sortie (1 kHz)**.
- Dossier de travail au choix, interface en **7 langues** (FR, EN, DE, ES, IT, ZH, RU), mode d'emploi PDF intégré.

### Communauté / Community
[![Groupe Facebook TxPix — affiche de M7WUV](docs/images/groupe_facebook_m7wuv.jpg)](https://www.facebook.com/groups/TXPix)

**Groupe Facebook TxPix**, animé par M7WUV : partagez vos images reçues et émises, posez vos questions, rencontrez les autres OM.
*Facebook group TxPix, run by M7WUV: share your received and sent pictures, ask questions, meet other operators.*

👉 https://www.facebook.com/groups/TXPix

*Affiche / poster : M7WUV.*

### Nouveautés depuis la 0.46
- **Mode réduit** (683 × 728) : TxPix tient dans la moitié d'un écran de 1366 × 768, à côté d'HFImage, avec RX | TX, les stations, les Rx OK et le dernier message traduit.
- **Webcam** : une photo prise dans TxPix part dans l'onglet TX.
- **Glisser-déposer** d'une image (ou de son lien) dans l'onglet TX ; **copier / coller** les images RX et TX (Ctrl+C, Ctrl+V).
- Bouton **ID** en CW, écrit dans la cascade, ou les deux ; image reçue **retirée de l'écran** ou **supprimée**.
- **Spectre** plein et réactif au-dessus de la cascade, comme HFImage.
- Liste des stations triée **A-Z ou par fréquence** ; **Sites des stations** qui s'ajuste à la taille de la fenêtre.
- **Postes SDR** : Thetis / PowerSDR (commandes ZZ), SmartSDR (Flex) avec DAX, vrai Kenwood TS-2000.
- Fenêtre **Nouveautés** avant chaque mise à jour (la version proposée et celle d'avant), comme HFImage.
- En cas de plantage : **fichiers de diagnostic** dans Documents\TxPix\Diagnostic (TxPix_demarrage.txt, TxPix_plantage.txt, TxPix_journal.txt) et trois versions de la bibliothèque du son essayées toutes seules (pilotes DAX, cartes virtuelles).

*New since 0.46:* compact mode (683 × 728, next to HFImage), webcam photos, drag and drop and copy / paste of pictures, ID button in CW, on the waterfall or both, remove or delete a received picture, filled and responsive spectrum, station list sorted A-Z or by frequency, resizable Station sites, SDR rigs (Thetis / PowerSDR, SmartSDR with DAX, genuine TS-2000), What's new window before each update, diagnostic files and fallback sound libraries after a crash.

| | |
|---|---|
| ![Mode réduit](docs/images/mode_reduit.jpg) | ![Webcam](docs/images/webcam.jpg) |
| Mode réduit | Photo avec la webcam |

### TxPix et HFImage ensemble

Les deux programmes tournent en même temps sur le même poste : HFImage garde le port CAT et le partage (Réglages → Poste → « Partager le poste », port 4532), TxPix passe par lui tout seul (fréquence, S-mètre, émission). Ici, TxPix en haut et HFImage en bas, sur 7,058 MHz.

<a href="docs/images/txpix_et_hfimage.jpg"><img src="docs/images/txpix_et_hfimage.jpg" width="640" alt="TxPix et HFImage ouverts en même temps, le poste partagé par le CAT"></a>

| | |
|---|---|
| ![Carte des Rx OK](docs/images/carte_rxok.jpg) | ![Sites des stations](docs/images/sites_stations.jpg) |
| Carte animée des Rx OK (dernière image) | Sites des stations |
| ![Réglages](docs/images/reglages.jpg) | ![Poste radio](docs/images/poste_radio.jpg) |
| Réglages | Réglages du poste (comme WSJT-X), poste partagé avec HFImage |
| ![Galerie](docs/images/galerie.jpg) | ![WAVE](docs/images/wave.jpg) |
| Les 30 dernières images | Fichiers WAVE d'ouverture et de fin |
| ![Texte waterfall](docs/images/texte_waterfall.jpg) | |
| Texte dans la cascade | |

## Démarrage rapide (Kenwood TS-890 / TS-990)

1. Poste en **LSB** ou **USB** sur la fréquence, source audio de DATA SEND = **USB Audio**, **DATA VOX sur OFF**.
2. Lancez TxPix : au premier lancement, l'**assistant de réglage** vous guide en 5 étapes (station, carte son, poste, serveur, image d'essai) ; il se relance par ⚙ → **Assistant de réglage…**. Ou bien, onglet **Réglages** :
   - indicatif, prénom et locator ;
   - sortie « Haut-parleurs (USB Audio CODEC) », entrée « Microphone (USB Audio CODEC) » ;
   - **Régler le poste radio…** : « Kenwood (détection automatique) », port COM virtuel du poste, 115200 bauds, PTT **CAT**, source audio **Arrière / Data** ;
   - **Régler le serveur…** : l'accès FTP de votre site et l'adresse publique du dossier des images (vérifiée par TxPix).
3. **Tester la sortie (1 kHz)** et réglez le niveau pour que l'ALC ne bouge pas.
4. Onglet **TX** → **Image…** → **ÉMISSION**. Les Rx OK arrivent dans la liste et sur la carte.

📘 **[Mode d'emploi (PDF)](src/TxPix_mode_emploi.pdf)** · **[User manual (PDF, English)](src/TxPix_user_manual_EN.pdf)** — aussi dans le programme : ⚙ → Mode d'emploi (PDF). Nouveautés : **[CHANGELOG.md](CHANGELOG.md)**.

## Important

- TxPix demande **TxPix des deux côtés**, de préférence à jour. Pour échanger avec EasyPal ou QSSTV, utilisez [HFImage F4GOP](https://github.com/f4gopdenis-cyber/HFImage_F4GOP).
- Il faut un **hébergement web avec accès FTP** (celui de votre site ou de votre radio-club, ou QSL.net, gratuit pour les radioamateurs) : c'est là que part l'image. Le mode d'emploi a un chapitre « Quel hébergement choisir ? ».
- La liste des stations en ligne passe par un serveur MQTT public (`broker.hivemq.com`). Elle ne partage que l'indicatif, le prénom, le locator, la fréquence, l'état émission / réception, la version et, si vous l'avez activé, l'adresse de votre dernière image reçue. On peut la désactiver dans **Réglages → Stations en ligne**.
- Diagnostic : `TxPix_F4GOP.exe --selftest rapport.txt` (modem, cartes son, accès Internet, certificats).

## Lancer depuis les sources

```
pip install -r requirements.txt
python src/txpix.py
```
Tests : `python -m unittest discover -s tests`. Fabrication : `pyinstaller src/TxPix.spec`. GitHub fabrique et publie les trois versions à chaque nouveau numéro (voir `.github/workflows/release.yml`).

## Organisation du dépôt

| Dossier | Contenu |
|---|---|
| `src/` | Programme Python, modes d'emploi PDF, fond de carte (`carte.bin`), émoticônes, recette PyInstaller |
| `tests/` | Tests du modem GMSK, de la chaîne de réception, du coupe-QRM, de la mise à jour |
| `docs/` | Captures d'écran, fabrication du mode d'emploi, bancs d'essai du modem et du coupe-QRM |
| `CHANGELOG.md` | Historique des versions |
| `THIRD_PARTY.md` | Composants utilisés et leurs licences |

## Auteur, dédicace et intelligence artificielle

Programme **dédié à Richard B. Come, W3WVG** (Dick), d'Erie, Pennsylvanie, auteur d'EZ Pix et de Digi-Sites, en remerciement pour son travail au service des radioamateurs qui échangent des images.

TxPix a été conçu par Denis F4GOP, qui en a choisi chaque fonction, l'a testé sur l'air avec sa station et l'a fait évoluer avec les retours des utilisateurs. Le code a été écrit en grande partie avec l'aide de l'**intelligence artificielle Claude** (Anthropic). Poste radio et envoi FTP : modules d'HFImage F4GOP.

## Licence

TxPix F4GOP — © 2026 Denis F4GOP.

Logiciel **libre et gratuit**, sous licence **GNU GPL v3** (texte officiel : [LICENSE](LICENSE)). Vous pouvez l'utiliser, le copier, le partager et le modifier. Une version modifiée que vous distribuez doit rester sous la même licence, avec ses sources, et garder la mention de l'auteur.

Composants tiers (Natural Earth, Twemoji, CustomTkinter, NumPy, Hamlib…) : voir [THIRD_PARTY.md](THIRD_PARTY.md).

## Contact

F4GOP — Denis — f4gop.denis@gmail.com

73 !

---

*English: TxPix F4GOP is a free program for Windows and Linux that sends HF pictures in hybrid mode, EZ Pix-style: the picture is uploaded by FTP to your web site and checked through its public link, then a short GMSK frame (6.5 s, 250 Bd, 1500 Hz, about 260 Hz wide) announces it on the air. Receiving stations decode the frame, download the picture, check it (size + CRC32) and send back a "Rx OK" over the Internet. Features include an animated Rx OK map (pasteable as an animated GIF), an online station list over MQTT, "Station sites" (each station's last received picture), text messages with automatic translation, a QRM cutter, "wait for clear frequency", CAT control like WSJT-X (Kenwood direct, Hamlib, OmniRig, FLRig, TCI) with automatic DATA mode, rig sharing with HFImage, and automatic updates. Download the file for your system from the table above, unzip the `TxPix_F4GOP` folder anywhere (not in `Program Files`) and run `TxPix_F4GOP`. The interface is available in English (Settings → Appearance → Language); English manual: ⚙ → User manual (PDF).*
