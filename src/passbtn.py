"""0.49.20 (F4EEH) : bouton « Afficher » / « Masquer » à côté d'un mot de passe (comme HFImage 3.04)."""
from lang import tr


def link(entry, button):
    """Relie le bouton au champ. Le mot de passe est caché à l'ouverture de la fenêtre."""
    def show(on):
        entry.configure(show="" if on else "•")
        button.configure(text=tr("Masquer" if on else "Afficher"))
    button.configure(command=lambda: show(bool(entry.cget("show"))))
    show(False)
