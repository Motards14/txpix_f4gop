#!/bin/sh
# TxPix F4GOP (Linux) : ajoute TxPix au menu des applications et sur le bureau.
# A lancer une fois depuis le dossier du programme :  sh installer_menu.sh
D="$(cd "$(dirname "$0")" && pwd)"
ICON="$D/_internal/txpix.png"
mkdir -p "$HOME/.local/share/applications"
F="$HOME/.local/share/applications/txpix-f4gop.desktop"
cat > "$F" <<FIN
[Desktop Entry]
Type=Application
Name=TxPix F4GOP
Comment=Images HF en mode hybride (annonce GMSK + Internet)
Exec="$D/TxPix_F4GOP"
Path=$D
Icon=$ICON
Terminal=false
Categories=HamRadio;Network;
FIN
chmod 755 "$F" "$D/TxPix_F4GOP"
DESK="$(xdg-user-dir DESKTOP 2>/dev/null || echo "$HOME/Desktop")"
if [ -d "$DESK" ]; then
  cp "$F" "$DESK/" && chmod 755 "$DESK/txpix-f4gop.desktop"
  gio set "$DESK/txpix-f4gop.desktop" metadata::trusted true 2>/dev/null
fi
echo "TxPix F4GOP est dans le menu des applications (et sur le bureau)."
