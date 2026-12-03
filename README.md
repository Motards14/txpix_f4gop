# TxPix F4GOP

**Images HF en mode hybride : l'image passe par Internet, une courte trame GMSK l'annonce sur l'air.**
*HF images in hybrid mode: the picture goes over the Internet, a short GMSK frame announces it on the air.*

TxPix est dédié à **Richard B. Come, W3WVG** (Dick), d'Erie, Pennsylvanie, auteur d'EZ Pix et de
Digi-Sites, en remerciement pour son travail au service des radioamateurs qui échangent des images.
— Denis F4GOP

## Télécharger

Dernière version : **[Releases → latest](https://github.com/Motards14/txpix_f4gop/releases/latest)**

| Système | Fichier |
|---|---|
| Windows 10 / 11 | `TxPix_F4GOP_Windows.zip` |
| Windows 7 / 8 | `TxPix_F4GOP_Win7.zip` |
| Linux (Ubuntu 22.04+, Debian 12+, Mint 21+…) | `TxPix_F4GOP_Linux.tar.gz` |

1. Décompressez le dossier `TxPix_F4GOP` où vous voulez (Documents, Bureau, `D:\Radio`…), pas dans
   `C:\Program Files`.
2. Lancez `TxPix_F4GOP.exe` (Linux : `TxPix_F4GOP` ; `sh installer_menu.sh` l'ajoute au menu).
3. Au premier lancement, choisissez où TxPix range ses fichiers : **Documents\TxPix** (recommandé)
   ou un autre dossier (modifiable ensuite dans Réglages).
4. Ensuite, **TxPix se met à jour tout seul** : un bandeau annonce chaque nouvelle version,
   « Mettre à jour » l'installe et relance le programme.

## Soutenir TxPix / Support TxPix

TxPix est **gratuit** et le restera. Si le programme vous plaît et que vous voulez soutenir son développement, un don est possible par PayPal :
👉 **[paypal.me/F4GOP](https://www.paypal.com/paypalme/F4GOP)**

*TxPix is **free** and will stay free. If you enjoy it and wish to support its development, you can make a donation with PayPal:* 👉 **[paypal.me/F4GOP](https://www.paypal.com/paypalme/F4GOP)**

Merci ! / Thank you! — 73, Denis F4GOP

## Principe

- **Émission** : l'image est déposée par FTP sur votre site et vérifiée par son lien public, puis
  une trame GMSK de 6,8 s part sur l'air (250 bauds, 1500 Hz, environ 260 Hz de large, trille
  façon EZ Pix) : indicatif, taille, CRC32, date, dossier de l'image et locator.
- **Réception** : la trame est décodée, l'image téléchargée et vérifiée (taille + CRC32), affichée
  et rangée ; un **Rx OK** peut être renvoyé à l'émetteur, et apparaît sur sa carte animée.
- Messages texte, traduits automatiquement à la réception ; 7 langues (FR, EN, DE, ES, IT, ZH, RU).
- Poste radio par CAT (Kenwood, Hamlib, FLRig, OmniRig, TCI…), DATA auto, cascade, WAVE, texte
  waterfall, image du correspondant, logo, bulles et émoticônes animées, Site web / Digi-Sites,
  apparence comme HFImage.

Mode d'emploi : [PDF en français](src/TxPix_mode_emploi.pdf) · [PDF in English](src/TxPix_user_manual_EN.pdf) · [`src/LISEZMOI.txt`](src/LISEZMOI.txt) · Nouveautés : [`CHANGELOG.md`](CHANGELOG.md)

## English

TxPix sends pictures of any size over the Internet (FTP upload to your web site) and announces
them on HF with a short GMSK frame (250 Bd, 1500 Hz, ~260 Hz wide, 6.8 s). Receiving stations
decode the frame, download the picture and check it (size + CRC32), then can send back a
"Rx OK". Download the file for your system from the table above, unzip the `TxPix_F4GOP` folder
anywhere (not in `Program Files`) and run `TxPix_F4GOP`. The program updates itself. The interface
is available in English (Settings → Appearance → Language).

## Depuis les sources / From source

```
pip install -r requirements.txt
python src/txpix.py
```
Tests : `python -m unittest discover -s tests`. Fabrication : `pyinstaller src/TxPix.spec`
(GitHub fabrique et publie les trois versions à chaque nouveau numéro, voir
`.github/workflows/release.yml`).

## Licence et crédits

GNU GPL v3 (voir `LICENSE`). Programme écrit par **F4GOP** avec l'aide d'une intelligence
artificielle (**Claude**, Anthropic). Poste radio et envoi FTP : modules d'HFImage F4GOP.
Composants tiers : voir [`THIRD_PARTY.md`](THIRD_PARTY.md). Contact : f4gop.denis@gmail.com
