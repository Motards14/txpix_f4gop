# Nouveautés de TxPix F4GOP

## Version 0.49.20 — bouton pour revoir le mot de passe du serveur (F4EEH)
- Mot de passe FTP oublié ? Un bouton « Afficher » est maintenant à côté du mot de passe, dans
  Réglages → Serveur hybride, dans « Site web / Digi-Sites » et dans l'assistant de réglage. Un second
  clic (« Masquer ») le cache, et il est toujours caché quand on ouvre la fenêtre. Le mot de passe
  enregistré se relit seulement sur le même PC, avec le même compte Windows. Merci à Gérard F4EEH.

## Version 0.49.19 — l'image suit le texte de « Envoi Texte » (M0GRY)
- Avec « Txt inclus » allumé, le texte de la fenêtre « Envoi Texte » est écrit en bas de l'image.
  Quand on le changeait (par exemple après un changement de poste), l'image affichée dans l'onglet TX
  gardait l'ancien texte. Elle se met maintenant à jour toute seule quand on ferme la fenêtre.
  Rappel : ce texte est à part des infos de « Ma station » ; pensez à changer les deux. Merci à M0GRY.
- Mode d'emploi : si le son ne sort pas vers le poste, vérifier que le « Son spatial » de Windows
  est désactivé. Merci à G8IC.

## Version 0.49.18 — le poste ne reste plus en émission après un essai (G8IC)
- Avec certaines interfaces (ici une ZLP DigiMaster Pro3), le port COM choisi met le poste en
  émission par la ligne RTS. Après « Tester le CAT » ou « Tester le PTT », le poste restait en
  émission et il fallait éteindre l'interface. TxPix baisse maintenant les lignes RTS et DTR avant de
  fermer le port du poste (sauf si vous les avez forcées sur « Haut »). Le mode d'emploi explique
  comment reconnaître le port PTT d'une interface à plusieurs ports COM. Merci à G8IC.

## Version 0.49.17 — commande CAT mal recopiée signalée (G8IC)
- Commandes CAT personnalisées : une commande en hexadécimal avec un chiffre en trop ou en moins
  (par exemple « 000000018 » au lieu de « 0000000088 ») n'était pas comprise par le poste, qui
  restait en émission. TxPix le signale maintenant : « Tester le PTT » ne lance pas l'essai et dit
  quelle commande corriger, et OK demande confirmation. Il faut 2 chiffres par octet. Merci à G8IC.

## Version 0.49.16 — Icom IC-7110 dans la liste des postes (M0KLL)
- Keith M0KLL vient de recevoir un Icom IC-7110 (adresse CI-V BAh). Il apparaît maintenant dans
  la liste des postes (Icom → IC-7110), avec l'adresse CI-V BA proposée par défaut.
  Hamlib ne connaît pas encore ce poste : TxPix le pilote comme son prédécesseur, l'IC-7100, à
  l'adresse CI-V BAh, et le dit dans le Journal. Si le poste ne répond pas : Set → Connectors →
  CI-V → adresse BAh, et « CI-V USB Port » sur « Unlink from [REMOTE] ». Merci à M0KLL.

## Version 0.49.15 — DATA auto aussi en FM, pour la SSTV numérique sur 144 MHz (M0GRY)
- Le bouton « DATA auto » ne savait faire que LSB → LSB-DATA et USB → USB-DATA. Un poste en FM
  restait en FM (« mode laissé tel quel ») et il fallait passer en FM-DATA à la main.
  Maintenant, si le poste est en FM, TxPix le passe en FM-DATA juste avant d'émettre, puis le
  remet en FM à la fin. Ça marche avec Kenwood en direct, Hamlib (la plupart des Icom et Yaesu :
  IC-9700, IC-705, FT-991A…) et FLRig. OmniRig et TCI n'ont pas de mode FM-DATA : TxPix le dit
  dans le Journal et laisse le poste en FM. Merci à M0GRY.

## Version 0.49.14 — le mode réduit tient dans l'écran (M0GRY)
- Sur un écran de 19 pouces, la fenêtre du mode réduit pouvait dépasser en bas de l'écran. Quand
  Windows agrandit l'affichage (réglage « Échelle » à 125 % ou 150 %), la fenêtre et sa taille
  minimale étaient agrandies d'autant : à 150 %, plus de 1000 points de haut. Maintenant, au
  démarrage et en passant en mode réduit, TxPix vérifie la place disponible : si la fenêtre dépasse,
  elle est rapetissée et remontée pour tenir dans l'écran. On peut aussi la rendre plus petite à la
  souris qu'avant. Merci à M0GRY.

## Version 0.49.13 — Yaesu FT-897D : le PTT revient en réception (G8IC)
- Avec « Commandes CAT personnalisées » et un ancien Yaesu (FT-817, FT-857, FT-897), le poste
  pouvait passer en émission et y rester : il ratait la commande « PTT arrêt », envoyée trop vite.
  TxPix envoie maintenant ces commandes lentement (un octet toutes les 5 ms) et avec 2 bits de stop,
  comme ces postes le demandent (sauf si vous avez choisi vous-même « Bits de stop »). « PTT arrêt »
  est aussi envoyé une deuxième fois, pour tous les postes, pour ne jamais rester en émission.
  Merci à G8IC.

## Version 0.49.12 — plus de stations bloquées au rouge (F4GOP)
- Des stations restaient en rouge (« * », en émission) pendant plusieurs minutes sans rien émettre.
  TxPix se disait « en émission » dès le clic sur ÉMISSION : pendant le dépôt de l'image, la
  vérification du lien et l'attente « Fréquence occupée » (jusqu'à 5 min). Avec « Attendre fréquence
  libre », les stations qui attendaient se voyaient en rouge entre elles et s'attendaient les unes les
  autres. Maintenant une station passe en rouge seulement pendant que son poste émet vraiment (PTT
  appuyé). Pour les stations qui ont encore une ancienne version : une station rouge depuis plus de
  2 minutes n'est plus affichée en rouge et ne bloque plus votre émission. Merci à F4GOP.

## Version 0.49.11 — mise à jour automatique plus sûre (G8IC)
- Chez certains, la mise à jour s'arrêtait après le téléchargement avec « Update failed : unknown
  encoding: ascii ». Le petit fichier qui remplace le programme est maintenant écrit autrement : ce
  message ne peut plus arriver. Si l'installation échoue quand même, TxPix propose d'ouvrir la page de
  téléchargement pour installer la nouvelle version à la main. Merci à G8IC.

## Version 0.49.10 — bouton OK toujours visible dans « Poste radio » (G8IC)
- Avec « Commandes CAT personnalisées (comme EasyPal) », la fenêtre Poste radio devenait trop haute :
  sur un portable, les boutons OK et Annuler étaient sous le bas de l'écran. Ils sont maintenant juste
  sous « Tester le CAT / Tester le PTT ». La fenêtre peut être agrandie ou réduite, et si elle est plus
  haute que l'écran, une barre de défilement apparaît. Touche Entrée = OK, Échap = Annuler.
  Merci à G8IC.

## Version 0.49.9 — plus de fausse « Erreur » à la fermeture (W0TTP)
- Pendant la relance après une mise à jour (ou à la fermeture), le Journal affichait parfois
  « Erreur : can't invoke "winfo" command: application has been destroyed », et un fichier de plantage
  était écrit. Ce n'était pas un vrai problème : la cascade voulait se redessiner alors que la fenêtre
  était déjà fermée. TxPix arrête maintenant de rafraîchir la fenêtre avant de la fermer. Merci à W0TTP.

## Version 0.49.8 — indicatifs longs, son des annonces ratées (W0TTP)
- Indicatif de plus de 10 caractères (« N9RYT/WAYNE ») : les images n'étaient jamais reçues (erreur 404).
  L'annonce ne transporte que 10 caractères : les autres stations cherchaient N9RYTWAYN_…jpg alors que
  le fichier déposé s'appelait N9RYTWAYNE_…jpg. Le fichier porte maintenant le nom de l'annonce.
- Annonce entendue mais pas décodée : TxPix garde 15 s du son reçu (TxPix_annonce_ratee_….wav, dans le
  dossier Diagnostic, les 5 derniers) et le rapport pour F4GOP les contient. F4GOP peut ainsi écouter et
  rejouer l'annonce ratée pour trouver pourquoi. Merci à W0TTP.

## Version 0.49.7 — Journal en anglais propre (KT4JW)
- La ligne « DATA auto : … passé en PKTLSB par Hamlib » est traduite (elle restait en français).
- En anglais : « kB » / « MB » au lieu de « ko » / « Mo », point décimal (« 0.2 s », « 7.058 MHz »)
  et « Online: » sans espace avant les deux-points. Autres langues : « kB » ; la virgule reste là où
  elle est d'usage. Les liens et les noms de fichiers ne sont pas touchés. Merci à KT4JW.

## Version 0.49.6 — le Journal dit ce qui s'est passé à la réception
- Annonce entendue mais pas décodée (par exemple deux stations en même temps) : « Annonce entendue
  à 12:08:26 mais pas décodée (deux stations en même temps, ou brouillage ?) ». Seulement pour une
  vraie annonce (aucune fausse alerte en 10 min de bruit), pas si une autre copie de la même
  annonce (2×, 3×) est décodée, et au plus une ligne toutes les 30 s. Dit aussi quand l'autre station
  (ou un Rx OK, un texte) est décodée au même moment : seule une répétition de l'annonce compte.
- Même image renvoyée : « Même image que celle reçue à 12:07 de KT4JW : pas retéléchargée. »
  Une seule ligne par renvoi, même en 2× ou 3×. Avant, rien n'était écrit et l'OM croyait l'avoir
  ratée. Merci à W0TTP.

## Version 0.49.5 — ÉMISSION rouge seulement en émission
- Au repos, le bouton ÉMISSION a la même couleur que les autres boutons.
- Pendant l'envoi : orange pour la préparation (« ■ ARRÊTER », « ■ Dépôt X % », « ■ Vérification »),
  violet pour « ■ Fréquence occupée », rouge seulement quand le poste émet (« ■ EN ÉMISSION »).
- Texte plus long que le bouton : police 10, rien n'est coupé.

## Version 0.49.4 — vrais boutons en relief (3D)
- « Boutons en relief (3D) » (Réglages → Apparence) donne maintenant de vrais boutons en relief,
  comme ceux d'HFImage : moitié haute brillante, dégradé vers le bas, liseré clair, coins arrondis.
  Plus clairs au survol, enfoncés quand on clique. Avant, la case ne changeait presque rien.
- Pour les 12 boutons de la colonne de gauche et les 3 boutons du bas (Mode complet, Carte, Réglages).
  Case décochée : les boutons restent comme avant.

## Version 0.49.3 — Sites des stations : la bonne vignette
- Quand une station reçoit une nouvelle image, sa vignette est bien refaite. Avant, la vignette
  restait l'ancienne image (même après « Actualiser ») alors qu'un clic ouvrait la nouvelle ;
  seul « Ajuster à la fenêtre » les faisait apparaître. Merci à F4EEH.

## Version 0.49.2 — boutons sur toute la largeur
- Comme dans HFImage, les 4 boutons de chaque ligne prennent toute la largeur : la colonne
  ÉMETTRE / POSTE / FICHIERS est retirée (même ordre des boutons).
- Fini le texte coupé en mode réduit (« Envoi Texte », « Log Station ») : si un texte ne tient
  pas, ce bouton passe en police 10 au lieu de 11.

## Version 0.49.1 — boutons façon HFImage
- Boutons de la colonne de gauche comme ceux d'HFImage : plus hauts, arrondis, liseré clair,
  texte 11 gras, un peu plus espacés ; allumés dans la couleur d'accent de l'ambiance.

## Version 0.49 — nouveau look, plus lisible
- Boutons rangés en trois groupes nommés : ÉMETTRE (ÉMISSION, ID, Envoi Texte, Txt inclus),
  POSTE (Accord, Écoute, WAVE, Log Station), FICHIERS (Image…, IMG/QSL, Dossier, Réglages).
- Réception : les étapes Signal › Sync › Trame › Téléch. › Image forment une frise ; chaque étape
  s'allume en entier. Textes du panneau un cran plus grands.
- En-tête : ce qui va bien reste discret, un problème ressort en orange plein (⚠).
- Colonne de gauche un peu plus large. Le même look dans toutes les ambiances et en mode réduit.

## Version 0.48.23 — serveurs FTP avec des noms accentués
- Correction : « 'utf-8' codec can't decode byte 0xe9 » juste après le dépôt (100 %), quand le
  dossier du serveur contient des fichiers aux noms accentués en Latin-1 (« été.jpg »). La liste
  est maintenant lue sans erreur ; les réponses du serveur avec des accents ne bloquent plus.

## Version 0.48.22 — barre RX : bleu, vert, orange, rouge
- Niveau d'entrée trop faible : la barre RX devient bleue (au lieu d'orange) ; vert = bon, orange
  = un peu fort, rouge = saturation. Le mode d'emploi a une page illustrée sur ce réglage.

## Version 0.48.21 — le bon niveau de réception se voit
- La barre RX (niveau d'entrée de la carte son) se colore : verte entre -45 et -20 dBFS (bon
  niveau avec le bruit de la bande), orange si trop faible ou un peu fort, rouge si la carte son
  sature. Un clic sur la barre explique le bon réglage dans le Journal (merci KR4SO).

## Version 0.48.20 — petite retouche du Journal
- Ligne « DATA auto » : « …par CAT (0,4 s). » au lieu de « …par CAT. (0,4 s) ».

## Version 0.48.19 — l'émission part plus vite
- « Attendre fréquence libre » : si la fréquence est libre dès le départ, l'émission part tout de
  suite (TxPix attendait toujours 2 s). Les 2 s de calme restent après une station entendue.
- DATA auto : le mode du poste n'est plus relu deux fois avant de passer en DATA ; le Journal
  indique la durée du passage (ex. « … par CAT (0,4 s) »).

## Version 0.48.18 — vérification du lien public bien plus rapide
- Une grosse image (plus de 192 Ko) n'est plus retéléchargée en entier pour vérifier le lien
  public : TxPix lit son début, sa fin et sa taille en ligne. Une photo de 2,5 Mo se vérifiait en
  plus de 5 s ; c'est maintenant une fraction de seconde. Un dépôt incomplet ou une page d'erreur
  à la place de l'image sont toujours détectés.

## Version 0.48.17 — un seul dossier pour le diagnostic
- Les fichiers de diagnostic (démarrage, plantage, journal) et les rapports pour F4GOP vont dans
  Documents\TxPix\Diagnostic au lieu d'être éparpillés dans Documents. Ceux des versions
  d'avant y sont rangés tout seuls au premier lancement.

## Version 0.48.16 — poste partagé : retour au réglage d'avant
- « Partager le poste » avec un Kenwood : Hamlib reprend son propre réglage du port série, comme
  jusqu'à la 0.48.13 (le changement de la 0.48.14 marchait moins bien). Le contrôle de flux choisi
  dans la fenêtre Poste radio reste respecté ; le journal de Hamlib reste dans le rapport.

## Version 0.48.15 — FlexRadio DAX lancé après TxPix : « Actualiser » sans plantage
- Avant de relire la liste des cartes son, TxPix l'essaie dans un petit processus à part. Si elle
  y plante (pilote FlexRadio DAX 2.0…), TxPix essaie les autres versions de la bibliothèque du son
  (B : MME + WASAPI, C : MME seul), retient celle qui marche et se relance avec elle : DAX RX / DAX TX
  apparaissent. Si aucune ne marche, TxPix garde l'ancienne liste et l'explique (merci KK4TW).

## Version 0.48.14 — poste Kenwood partagé par le port DB9
- « Partager le poste » avec un Kenwood (TS-890S, TS-990S…) branché sur le port série DB9 : Hamlib
  ouvre maintenant le port comme TxPix en direct, sans contrôle de flux matériel (il attendait un
  signal CTS absent et le poste ne répondait plus). Un contrôle de flux choisi par l'OM est respecté.
- Le rapport pour F4GOP contient aussi le journal de Hamlib (rigctld).

## Version 0.48.13 — pilotes audio FlexRadio DAX : plus de plantage en boucle
- Si un pilote audio (FlexRadio DAX, carte virtuelle…) fait fermer TxPix pendant l'écoute, la
  relecture des cartes son ou l'émission, le lancement suivant démarre en sécurité : « Afficher tous
  les pilotes » décoché (cartes MME), pas d'écoute automatique, message qui explique (merci KK4TW).
- Une carte son hors MME (WASAPI, DirectSound) est d'abord essayée dans un petit processus à part :
  si son pilote plante, seule cette carte est refusée, TxPix reste ouvert.

## Version 0.48.12 — grands caractères
- Réglages → Apparence → « Taille de l'affichage » : Normale, Grande (115 %) ou Très grande (130 %).
  Textes, boutons, onglets et listes grandissent ; la colonne de gauche et la fenêtre Réception
  suivent. Conseil : agrandir aussi la fenêtre (ou plein écran).

## Version 0.48.11 — choisir son hébergeur dans une liste
- Serveur hybride et assistant : liste « Mon hébergeur » (QSL.net, Free Pages Perso, hébergement
  cPanel, OVH, InfinityFree, Autre). TxPix remplit le serveur FTP, le dossier et le lien public :
  il ne reste que l'identifiant et le mot de passe.
- Les hébergeurs gratuits avec protection anti-robots (InfinityFree…) sont reconnus : « Tester le
  serveur » explique que les autres stations ne pourraient pas télécharger les images.

## Version 0.48.10 — rapport pour F4GOP en un clic
- ⚙ → « Préparer un rapport pour F4GOP… » : un seul fichier zip dans Documents, avec le résumé du
  PC (Windows, écran, cartes son, poste, serveur), les réglages SANS aucun mot de passe et les
  fichiers de diagnostic. « Écrire à F4GOP » prépare le message : il ne reste qu'à joindre le fichier.
- Le fichier de démarrage du lancement d'avant est gardé (TxPix_demarrage_precedent.txt) : après
  une fermeture brutale, il part dans le rapport.

## Version 0.48.9 — émission immédiate, même avec une liaison lente
- L'image TX est déposée sur le serveur à l'avance, 3 s après sa dernière modification : au clic
  sur ÉMISSION, l'annonce part tout de suite (idée de N9LV, pour les liaisons Internet lentes).
  Case « Déposer l'image à l'avance (émission immédiate) » dans Serveur hybride (cochée d'office).
- Le bouton montre où en est l'envoi : « ■ Dépôt 40 % », « ■ Vérification », « ■ Fréquence
  occupée », « ■ EN ÉMISSION ». Un clic l'arrête toujours.

## Version 0.48.8 — les nouveautés avant la mise à jour
- « Mettre à jour » montre d'abord les nouveautés de la version proposée et de celle d'avant ;
  « Mettre à jour » dans cette fenêtre lance la mise à jour, « Plus tard » la referme (comme HFImage).
  Plus de fenêtre après la mise à jour.

## Version 0.48.7 — fenêtre « Nouveautés »
- Au premier lancement après une mise à jour, une fenêtre montre les nouveautés de la version
  installée et de celle d'avant (comme HFImage). Elle se rouvre par ⚙ → « Nouveautés de TxPix… ».
  Dans les autres langues, traduction automatique.

## Version 0.48.6 — Sites des stations ajustable
- « Sites des stations » : case « Ajuster à la fenêtre » (cochée par défaut) : les vignettes
  grandissent ou rapetissent avec la fenêtre, toutes les stations restent visibles (demande de
  F4EEH). Taille et place de la fenêtre retenues (3e écran…).

## Version 0.48.5 — glisser-déposer une image
- Glisser une image sur l'onglet TX (ou sur l'image du mode réduit) : fichier de l'Explorateur ou
  image d'une page web (téléchargée dans le dossier TX). Cadre de couleur pendant le survol
  (demande de N9LV). Module tkinterdnd2 / TkDnD (MIT).
- Connexion FTP refusée : le message rappelle de vérifier les majuscules et minuscules de
  l'identifiant (cas rencontré par N9LV).

## Version 0.48.4 — hommage en image, bord des onglets
- « Dédié à W3WVG » : la fenêtre montre maintenant l'image de l'hommage (F4GOP) ; dans les autres
  langues, la traduction du texte s'affiche dessous.
- Le bord du bas du cadre des onglets RX / TX… n'est plus coupé avec le zoom de Windows (le cadre
  est dessiné à la taille réelle de sa zone de dessin).

## Version 0.48.3 — contours du bas
- Le contour du bas des cadres (stations, onglets) est de nouveau complet : les listes ne le
  recouvrent plus, et une petite marge évite qu'il soit coupé avec le zoom de Windows.

## Version 0.48.2 — spectre réactif
- Le spectre montre la dernière mesure (toutes les 85 ms) au lieu d'une moyenne sur 0,5 s :
  il bouge en direct comme dans HFImage ; seule l'échelle s'adapte lentement.

## Version 0.48.1 — spectre plein
- Spectre au-dessus de la cascade comme dans HFImage : surface pleine orangée avec un trait clair,
  plus de détail (moins lissé), de la marge en haut, petits traits d'échelle tous les 100 Hz.

## Version 0.48 — photo avec la webcam
- Bouton 📷 (à côté de la taille de l'image) et « Photo avec la webcam… » dans le clic droit de
  l'image TX : aperçu en direct (effet miroir au choix), compte à rebours de 3 s, « Prendre la
  photo », « Reprendre », « Utiliser cette photo » (enregistrée dans le dossier TX et mise dans
  l'onglet TX). Choix de la caméra et de la résolution, retenus.
- OpenCV (bibliothèque de la caméra) n'est chargé qu'à l'ouverture de la fenêtre : démarrage
  inchangé ; l'aperçu est préparé dans une tâche à part et se met en pause pendant une émission.

## Version 0.47.11 — retirer une image, ID dans la cascade
- Clic droit sur l'image RX : « Retirer de l'écran » (l'image disparaît de l'onglet RX, de la
  vignette et du mode réduit, le fichier reste) et « Supprimer l'image… » (demande de W0TTP).
- Réglages → Station → « Bouton ID : CW / Cascade / Les deux » : avec « Cascade », le bouton ID
  écrit l'indicatif en lettres dans la cascade (environ 2 s, 1000 Hz de large), comme l'ID vidéo
  de fldigi (demande de W0TTP).

## Version 0.47.10 — PTT par CAT du TS-2000
- Vrai Kenwood TS-2000 : passage en émission par « TX; » (sans paramètre, comme dans son manuel)
  au lieu de « TX1; » / « TX0; », que le TS-2000 ignorait (rapport de N9LV). Rien ne change pour
  les TS-590 / 890 / 990, ni pour Thetis / PowerSDR / SmartSDR (ZZTX).

## Version 0.47.9 — tri des stations par fréquence
- Bouton « A-Z / MHz » en haut de la liste des stations : en « MHz », les stations sur ma fréquence
  d'abord, puis les autres rangées par fréquence (demande de N9LV). Le choix est retenu.

## Version 0.47.8 — copier les images
- Copier une image dans le presse-papiers de Windows (Ctrl+C ou clic droit) : image TX telle qu'elle
  partira, image RX, images des 30 dernières RX / TX (demande de M7WUV).
- 30 dernières RX : un clic ouvre l'image dans une fenêtre, comme pour les TX ; « Afficher dans
  l'onglet RX » reste dans le clic droit.

## Version 0.47.7 — traductions
- 14 phrases qui restaient en français dans les autres langues (test du serveur, envoi arrêté,
  fréquence libre, Test CAT, Hamlib absent, effacer les messages…) ; « l'annonce » traduit dans
  les messages d'attente et de départ de l'émission.

## Version 0.47.6 — PortAudio de secours
- Windows : trois versions de PortAudio embarquées (A : MME + DirectSound + WASAPI ; B : MME + WASAPI ;
  C : MME seul). Après un plantage de la carte son au démarrage (pilotes FlexRadio DAX…), TxPix les
  essaie chacune dans un petit processus séparé et garde la première qui marche (W0TTP).
- Le résultat des essais est noté dans TxPix_demarrage.txt et dans le Journal.

## Version 0.47.5 — mode réduit : traduction et coller
- Mode réduit : le dernier message s'affiche traduit dès que la traduction arrive.
- Mode réduit : clic droit sur l'image (TX : coller, ouvrir, retoucher ; RX : mettre en ligne, ouvrir).
- Ctrl+V colle une image copiée, dans les deux modes (pas dans les zones de texte).

## Version 0.47.4 — toujours le PortAudio de TxPix
- Windows : sounddevice prenait d'abord un « portaudio.dll » trouvé dans le PATH (laissé par un autre
  programme radio) au lieu de celui de TxPix ; TxPix utilise maintenant toujours le sien.
  TxPix_demarrage.txt indique le PortAudio chargé et l'autre trouvé, s'il y en a un (W0TTP, DAX).
- Plus de rafales d'erreurs « 'str' object has no attribute 'master' » : molette de la souris
  au-dessus d'une liste déroulante (défaut de customtkinter, contourné).

## Version 0.47.3 — démarrage avec FlexRadio DAX
- Windows : TxPix est fabriqué avec son propre PortAudio 19.7, sans la méthode WDM-KS (accès direct
  aux pilotes du noyau) ni ASIO. Avec SmartSDR DAX ouvert, WDM-KS faisait planter TxPix au démarrage
  (rapport de W0TTP). Les cartes son MME / WASAPI / DirectSound et leurs noms ne changent pas.
- Garde-fou : si le lancement précédent s'est arrêté au chargement de la carte son, TxPix démarre
  sans carte son et l'explique ; le lancement suivant réessaie normalement.

## Version 0.47.2 — fichiers de diagnostic
- Trois fichiers dans le dossier Documents, pour trouver la cause d'un blocage ou d'un plantage :
  TxPix_demarrage.txt (chaque étape du démarrage ; la dernière ligne dit où TxPix s'est arrêté),
  TxPix_plantage.txt (ce que faisait chaque tâche au moment d'un plantage, même d'un pilote,
  et les erreurs non prévues), TxPix_journal.txt (copie du Journal, 1 Mo au plus).
- Ces fichiers ne sont jamais envoyés : on les joint soi-même à un e-mail.

## Version 0.47.1 — mode réduit : RX / TX
- Mode réduit : boutons RX | TX au-dessus de l'image (image reçue / image à émettre, clic pour la
  choisir), qui suivent l'émission et la réception comme les onglets du mode complet.
- Image plus grande, liste des stations plus petite, barre réglable entre les deux (position gardée).
- Légende des stations sur deux lignes ; dernier message limité à trois lignes.

## Version 0.47 — mode réduit
- Nouveau bouton « Mode réduit » (en haut à droite) : TxPix tient dans une moitié d'écran de
  1366 × 768 (683 × 728), pour l'utiliser à côté d'HFImage. Réception, boutons et cascade à gauche ;
  dernière image, stations / Rx OK, dernier message à droite ; pastilles raccourcies.
- Bouton « Mode complet » pour revenir. Chaque mode garde sa taille et sa place ; TxPix redémarre
  dans le dernier mode utilisé.

## Version 0.46.20 — PTT par CAT avec Thetis / PowerSDR
- Thetis et PowerSDR (Hermes, ANAN, Flex 1500/3000/5000…) se présentent comme un TS-2000 mais
  n'émettent pas sur « TX1; ». TxPix les reconnaît maintenant (réponse à « ZZFA; ») et passe en
  émission par ZZTX1; / ZZTX0;. « Tester le CAT » l'indique (rapport de N9LV).

## Version 0.46.19 — carte : étiquettes bien placées
- Carte des Rx OK : plus aucune étiquette posée sur une autre (avant, une étiquette sans place libre
  était posée sur sa voisine et pouvait la cacher). Recherche dans plus de directions, plusieurs
  ordres de placement essayés ; les étiquettes passent au-dessus des arcs et des points.

## Version 0.46.18 — carte : traits fins, animation gardée
- Arcs de la carte des Rx OK en traits fins, sans halo (fenêtre et GIF), tous de même épaisseur.
  Animation inchangée : carte complète au début (2 s), puis les arcs se dessinent, en boucle.
- GIF : palette avec toutes les nuances de chaque couleur d'arc (rien ne disparaît à la conversion).

## Version 0.46.17 — carte : arcs lumineux et carte complète en tête
- GIF de la carte des Rx OK : arcs lumineux de la 0.46.13, et la carte complète en première image
  (2 s) avant l'animation ; là où le GIF n'est pas animé, on voit toute la carte.

## Version 0.46.16 — retour de l'animation de la 0.46.13
- La carte des Rx OK reprend exactement l'animation de la 0.46.13 (arcs lumineux, la carte part
  vide puis les arcs se dessinent), à la demande de F4GOP. Les changements des 0.46.14 et 0.46.15
  (traits fins, carte complète en première image) sont retirés.

## Version 0.46.15 — GIF de la carte : la carte complète d'abord
- Le GIF « Coller en TX » commence par la carte complète (2 s), puis l'animation se rejoue.
  Partout où le GIF n'est pas animé (vignettes, aperçus, certains programmes), on voit toute la
  carte au lieu d'une carte vide.

## Version 0.46.14 — carte : traits fins pour tous les arcs
- Arcs de la carte des Rx OK (fenêtre et GIF) en traits fins de même épaisseur, chacun dans la
  couleur de son S/N. Avant, le halo des arcs rendait certains traits plus gros que d'autres.
  Halo gardé autour des points des stations ; comète et pulsation inchangées.

## Version 0.46.13 — nouvelle carte des Rx OK
- Fond de carte : océan en dégradé, terres avec un léger relief, halo bleuté des côtes.
- Arcs lumineux, couleur continue selon le S/N (rouge à -10 dB → vert vif à +25 dB), comète en
  tête de l'arc pendant le tracé.
- Étiquettes : indicatif, report en couleur, prénom et distance (km), sans chevauchement ;
  ma station avec son locator, qui pulse ; légende en dégradé.
- GIF « Coller en TX » : vrai halo autour des arcs, bandeau avec le logo, « Rx OK · F4GOP ·
  7,058 MHz », date et heure UTC, nombre de stations et meilleur DX. Environ 200 ko.
- Correction : le GIF rejoue bien l'animation depuis le début (avant, il pouvait partir déjà fini).

## Version 0.46.12 — la carte reste devant
- Carte des Rx OK, Sites des stations et Message reçu restent toujours devant la fenêtre de
  TxPix (comme HFImage), et se réduisent avec elle.
- « Coller en TX » : la carte reste au premier plan, TxPix passe sur l'onglet TX derrière elle,
  le bouton affiche « Collé ✓ » pendant 2 s. Avant, la carte passait derrière TxPix et on la
  croyait fermée.

## Version 0.46.11 — changement de bande : la bonne bande latérale
- Fréquence choisie dans le menu de TxPix : le poste passe aussi en LSB sous 10 MHz et en USB à
  partir de 10 MHz (60 m en USB) ; en DATA, il y reste (LSB-DATA ↔ USB-DATA). Avant, seule la
  fréquence changeait (7,058 LSB → 14,233 restait en LSB). Merci à M0GRY (Gary).
  Kenwood en direct, Hamlib, OmniRig, FLRig, TCI ; commandes personnalisées : fréquence seule.
- Le journal indique le mode obtenu (« QSY : 14,233 MHz, USB »).

## Version 0.46.10 — taille de la fenêtre
- Fenêtre plus petite possible : minimum environ 1100 × 800 (avant 1260 × 940), un peu plus avec
  une grande police (Arial +2 gras : environ 1200), pour que les titres des onglets tiennent.
- Taille, position, plein écran et séparateurs enregistrés tout seuls 2 s après chaque changement
  (avant : seulement à la fermeture ; perdus après une mise à jour ou un arrêt du PC) et retrouvés
  au lancement. Fenêtre sur un écran débranché : elle revient sur l'écran principal.
- Réglages → Apparence : bouton « Enregistrer la disposition » (avec confirmation).

## Version 0.46.9 — S/N et écart de fréquence exacts
- Écart de fréquence d'une annonce reçue : mesuré sur les bits décodés (avant : erreur de 5 à
  15 Hz). Banc : +40 → +40 Hz, -60 → -59 Hz, +90 → +90 Hz.
- S/N affiché : +1 dB d'étalonnage (il était toujours 1 dB trop bas). Banc AWGN de +10 à -6 dB :
  affiché = réglé ; « +0 dB » au lieu de « -0 dB ».
- Onglet Simulation : S/N à -3 dB par défaut (la trame 0.46 passe jusque vers -7 dB).

## Version 0.46.8 — nouveau logo
- Nouvelle icône : le logo TxPix de F4GOP (antenne, Terre, image), à toutes les tailles
  (programme, fenêtres, barre des tâches, Alt+Tab, menu Linux), un peu plus net en petit.
- En haut de la fenêtre, le logo (fond transparent) remplace « (●) TxPix », avec l'indicatif à côté.
- README : le nouveau logo à côté du titre.

## Version 0.46.7 — le décodeur laisse passer l'affichage
- Pendant ses essais de décodage (environ 3 par seconde dans le bruit), le décodeur rend la main
  à l'affichage entre deux essais et toutes les 256 étapes du décodage. Sous Windows, un essai
  pouvait faire attendre l'affichage (pire retard des clics 86 ms chez F4GOP, décodeur en marche).

## Version 0.46.6 — plus d'à-coups toutes les 2 secondes
- Avec un poste relié, TxPix redessinait toutes les 2 s tous les boutons de la grille et les
  pastilles d'état, même sans changement (75 ms chez F4GOP avec le thème Néon et les boutons en
  relief : petits à-coups, pire retard des clics 100 à 150 ms). Ils ne sont plus redessinés que
  quand leur état change vraiment. Banc : 16,8 ms → 0,2 ms.

## Version 0.46.5 — affichage plus léger
- Cascade : chaque nouvelle ligne est coloriée une seule fois, à son arrivée (avant : toute la
  cascade recoloriée à chaque rafraîchissement). Ajout d'une ligne sans recopier toute la cascade,
  calcul des niveaux plus rapide. Image identique, pixel pour pixel (vérifié sur 261 images :
  réception, émission, silence, changement de taille). Banc : environ 35 % de temps en moins.
- « Mesurer la vitesse » : nouveau détail « Dans _poll » : ce qui tourne à chaque rafraîchissement
  (S-mètre, voyants, journal, présence…) avec le temps de chacun.

## Version 0.46.4 — messages plus longs
- Un message peut faire **176 octets** (avant 65) : au-delà de 65, il part en 2 à 4 trames courtes à
  la suite (environ 6 s chacune, même sensibilité que la trame de la 0.46). Exemple : 87 octets =
  2 trames, environ 12 s.
- Fenêtre Envoi texte : le compteur montre les octets, le nombre de trames et la durée.
- Réception : les morceaux sont rassemblés et le message s'affiche en entier ; un morceau perdu est
  remplacé par « […] » (avec « 2 morceaux sur 3 »), sans accusé de réception. L'accusé part quand
  le message est complet.
- Les messages de 65 octets au plus partent comme avant (lisibles par toutes les stations en 0.46).
  Les longs messages ne sont lus que par les stations en 0.46.4 ou plus.
- « Répondre… » : le compteur est aussitôt à jour.

## Version 0.46.3 — fenêtre « Message reçu » et Répondre
- Fenêtre **Message reçu**, reprise d'HFImage : s'ouvre quand un correspondant envoie un message
  (indicatif, heure locale et UTC, S/N, message en entier et sa traduction), ◀ ▶ pour les messages
  de la session, cases « Ouvrir à chaque message reçu », « Bip », « Traduire » ; Copier, Fermer.
  Elle clignote dans la barre des tâches sans prendre le clavier.
- **Répondre…** : la fenêtre Envoi texte s'ouvre avec « F4EKQ de F4GOP : » déjà écrit, le curseur
  à la suite (un message en cours d'écriture : TxPix demande avant de le remplacer).
- Onglet Messages : clic droit sur un message reçu → « Répondre à F4EKQ ».

## Version 0.46.2 — messages en entier, gardés, et ouverts à la réception
- Message reçu d'un correspondant : la fenêtre principale passe sur l'onglet **Messages** (si une
  image est en train d'arriver : 10 s après son affichage, pour ne pas la cacher).
- Onglet Messages : messages en entier (retour à la ligne), et gardés d'un lancement à l'autre
  (les 200 derniers, avec la date s'ils ne sont pas du jour, traductions comprises).
  « Effacer les messages » les efface pour de bon.
- Fenêtre Envoi texte : le message choisi dans la liste s'affiche en entier dessous, avec qui l'a reçu.
- Message trop long (plus de 65 octets ; les lettres accentuées comptent pour 2) : refusé avec une
  explication. Avant, la fin était coupée sans rien dire.

## Version 0.46.1 — traductions et messages
- Interface en anglais (et dans les 7 langues) : la fenêtre « Serveur hybride » (note, « Tester »,
  résultats du test), la fenêtre « Site web / Digi-Sites », l'onglet Simulation et un exemple de
  « Ma station » étaient restés en français. Toutes les fenêtres ont été revues en anglais.
- Envoi d'un message : la fenêtre principale passe tout de suite sur l'onglet **Messages**.
- Onglet Messages : bouton **Effacer les messages** (avec confirmation).
- Fenêtre Envoi texte, liste « Messages envoyés — reçus par » : clic droit → **Supprimer ce
  message**, et bouton **Tout effacer…** (avec confirmation).
- Mode d'emploi : le chapitre Site web précise que TxPix dépose image1 (Digi-Sites) et txpix1
  (Sites des stations).

## Version 0.46 — nouvelle trame : plus sensible et plus courte
- **Trame courte de 56 octets avec un code correcteur plus fort** (taux 1/3 au lieu de 1/2) et son
  propre mot de synchro. Banc d'essai, 40 annonces par ligne, position et décalage de fréquence au
  hasard (trame 0.45.1 → trame 0.46) :
  - bruit seul à -6 dB : 15 → 38 ; à -7 dB : 3 → 29 (environ 2 dB de mieux) ;
  - fading ITU Moyen à -3 dB : 16 → 29 ; à 0 dB : 30 → 37 ; Bon à 0 dB : 29 → 33 ;
    Mauvais à +6 dB : 28 → 30.
- **Émission plus courte** : trille de 0,4 s (avant 1,1 s) : 6,5 s en tout au lieu de 6,8 s.
- Indicatif sur 7 octets et morceaux fréquents des liens (www.qsl.net/, hfimage/, txpix/,
  .free.fr/…) sur un octet : presque tous les liens tiennent. Lien trop long, ou texte de plus de
  47 caractères : la trame de 80 octets part automatiquement (rien n'est perdu).
- **Compatibilité** : TxPix 0.46 décode toujours les trames des versions précédentes. Une station
  en 0.45 ou avant ne décode pas les nouvelles trames : mise à jour conseillée (proposée toute seule
  au lancement).
- Vérification du mot de synchro un peu plus stricte (25 bits sur 32) : moins d'essais inutiles
  dans le bruit, la réception reste légère. Nouveaux tests automatiques.

## Version 0.45.1 — réception plus sensible (rien ne change à l'émission)
- Fading : le décodeur garde une seule échelle pour toute la trame. Dans un creux, les bits
  noyés gardent leur faible poids au lieu de compter autant que les bons. Banc, canal ITU Moyen
  à 0 dB : 18 -> 25 annonces sur 40 ; ITU Mauvais à +6 dB : 26 -> 29 ; jamais moins bien.
- Annonce répétée 2× ou 3× : si aucune copie ne passe seule, les copies sont additionnées avant
  le décodage. Banc, bruit seul à -7 dB : 0 -> 29 annonces sur 40 en 2×, 0 -> 37 en 3×.
- Compatible avec toutes les versions : les stations à jour en profitent aussi pour les annonces
  des stations restées en 0.44 / 0.45. Nouveau test automatique.

## Version 0.45 — assistant de réglage et nouveau mode d'emploi
- **Assistant de réglage** en 5 étapes, chacune avec « Passer » : votre station (indicatif, prénom,
  locator vérifié et montré sur une petite carte), la carte son (test 1 kHz, barre du son reçu),
  le poste (choix du poste, « Tester le CAT » avec fréquence et S-mètre), le serveur d'images
  (« Tester le serveur » explique un échec en clair : mot de passe refusé, dossier absent, lien
  public faux…), puis un résumé ✓ / ? / ⚠ et « Envoyer une image d'essai » (logo TxPix).
  Il s'ouvre au premier lancement si l'indicatif ou le serveur ne sont pas réglés, et à tout
  moment par ⚙ → Assistant de réglage…
- **Mode d'emploi PDF** refait, en français et en anglais, toutes les captures nouvelles :
  assistant, « Quel hébergement choisir ? » (QSL.net, pages perso, hébergement payant…),
  S-mètre et sa correction, Ma station, attente de fréquence libre, ■ ARRÊTER, carte des Rx OK,
  Sites des stations, messages avec accusés, TxPix et HFImage ensemble, Mesurer la vitesse,
  dépannage.
- L'essai automatique de la fabrication parcourt aussi les 5 pages de l'assistant.

## Version 0.44.13 — S-mètre juste à travers HFImage
- TS-890S / TS-990S lus par Hamlib (poste partagé avec HFImage, ou « Partager le poste ») : TxPix
  demande la valeur brute du poste (RAWSTR, 0-70) et la convertit avec la table du poste, comme en
  Kenwood direct. Le STRENGTH de Hamlib comptait environ 15 dB de trop (S5 au lieu de S2).
  Autres postes : inchangé. Nouveau test automatique.

## Version 0.44.12.1 — correction
- Réglages → Poste radio : le cadre « S-mètre » (Correction du S-mètre) n'apparaissait pas : un
  ancien réglage cachait tout ce qui contenait le mot « S-mètre » dans cette fenêtre.

## Version 0.44.12 — S-mètre plus juste et plus réactif
- S-mètre lu toutes les 0,5 s (avant : 2 s) ; il monte tout de suite et redescend en environ 1 s,
  comme une aiguille. Fréquence et mode restent lus toutes les 2 s.
- TS-990S / TS-890S : table d'étalonnage de Hamlib (S1 = 4, S3 = 11, S5 = 19, S7 = 27, S9 = 35).
- Clic sur le S-mètre : le journal dit comment il est lu (Kenwood direct, commande, valeur brute,
  ou par Hamlib / HFImage).
- Réglages → Poste radio : « Correction du S-mètre (dB) », de -30 à +30.

## Version 0.44.11 — dossier de TxPix rangé
- Les GIF de la carte (« Coller en TX ») vont dans le dossier « Cartes Rx OK », et les copies faites
  par « Effacer le log » dans « Sauvegardes du log ». Ceux déjà à la racine du dossier TxPix y sont
  rangés au lancement (le journal l'indique).

## Version 0.44.10 — Sites des stations, carte plus légère
- Sites des stations : un clic sur une vignette affiche l'image en grand (la fenêtre restait vide :
  elle cherchait la visionneuse d'HFImage). Clic droit → « Ouvrir la page de la station » ouvre sa
  page TxPix. Une station qui n'a encore rien reçu affiche « pas encore d'image reçue par TxPix »
  au lieu de « HTTP 404 ».
- Carte des Rx OK : 25 images/s pendant le tracé, puis 8 images/s pour les ondes ; rien n'est
  redessiné quand la fenêtre est réduite ou cachée.
- « Mesurer la vitesse » compte aussi la carte et Sites des stations quand elles sont ouvertes.

## Version 0.44.9 — Attendre fréquence libre selon la liste Stations
- La fréquence est occupée quand une station de la liste est en rouge (en émission) sur la même
  bande (160 m à 6 m), ou quand une trame TxPix est en cours de réception. TxPix part 2 s après la
  fin de cette émission (5 min d'attente au plus). Le critère du niveau sonore est retiré : un peu
  de bruit bloquait l'émission (signalé par F4GOP).

## Version 0.44.8 — Ma station, effacer le log
- ⚙ → « Ma station (infos sur les images)… » (aussi dans Réglages → Station) : la fenêtre « Mes
  conditions de trafic » d'HFImage. Poste (vide = lu par le CAT), puissance, antenne, QTH, autre ;
  indicatif, locator, fréquence, date et heure ; position, taille, police et couleurs. Le bandeau
  est ajouté sur les images émises si « Ajouter ces informations sur les images émises » est coché.
- Onglet Log : « Effacer le log… » (une copie stations_sauvegarde_date.csv est gardée dans le
  dossier TxPix). Onglet Journal : bouton « Effacer ».

## Version 0.44.7 — fréquence libre, ARRÊTER, Rx OK, décodeur allégé
- « Attendre fréquence libre » : fréquence occupée si une trame TxPix est en cours ou vient d'être
  reçue, si le son 300-2700 Hz dépasse de 3 dB le calme de la dernière minute (voix, HFImage,
  RTTY…), ou si une station TxPix en ligne émet à 3 kHz près. L'émission part après 3 s de calme
  continu ; le journal dit pourquoi elle attend. (Avant, seuls ±160 Hz autour de 1500 Hz étaient
  regardés, comparés au reste de la bande : un QSO BLU passait pour « libre ».)
- Pendant tout l'envoi, ÉMISSION devient « ■ ARRÊTER » (rouge) : arrêt possible pendant le dépôt
  de l'image, l'attente ou l'émission ; arrêté avant la trame, rien ne part sur l'air.
- Liste Rx OK : seulement l'image en cours, comme la carte « Dernière image » ; elle se vide au
  début de chaque nouvelle image (la carte garde l'historique).
- Décodeur : le mot de synchro est lu avant tout décodage complet. Même sensibilité (banc de
  -8 à -3 dB), 15 fois moins de décodages inutiles : 3 % d'un cœur au lieu de 22 % dans le bruit.

## Version 0.44.6 — OmniRig et DATA auto
- OmniRig : toutes les commandes passent par un seul fil, celui qui a ouvert OmniRig. Avant, DATA
  auto appelé pendant l'émission échouait (« interface marshalled for a different thread ») : le
  poste restait en USB phonie, prenait le son du micro, et les WAV ne partaient pas (signalé par
  M7WUV). Nouveau test automatique avec un faux OmniRig aussi strict que le vrai.
- Si DATA auto échoue quand même, le journal prévient que le son risque de ne pas être émis.
- Le Rx OK envoyé par radio part sans begin.wav / end.wav (environ 7 s au lieu de 16 s).

## Version 0.44.5 — mesure détaillée de la réception
- « Mesurer la vitesse » en deux moitiés : 10 s avec le décodeur, puis 10 s décodeur en pause
  (l'écoute et la cascade continuent ; le décodage reprend juste après), pour voir ce que le
  décodeur coûte à l'affichage.
- Détail de la réception : décimation, cascade, coupe-QRM, et dans le décodeur : mélange, recherche
  des trames, essais de décodage (nombre de trames essayées et bonnes).

## Version 0.44.4 — plus réactif sur les PC à beaucoup de cœurs
- NumPy calcule sur un seul fil : sur un PC à 12 cœurs, chaque petit paquet de son était réparti
  sur tous les cœurs, ce qui coûtait plus que le calcul et faisait attendre l'affichage.
- L'onglet Réglages est préparé en arrière-plan quelques secondes après l'ouverture, par petits
  morceaux (moins de 0,1 s chacun) : le premier clic est immédiat (avant : 1,2 s chez F4GOP).
- Le niveau d'entrée (barre et dBFS) n'est plus redessiné que 2,5 fois par seconde.

## Version 0.44.3 — réactivité, mesure de la vitesse
- ⚙ → « Mesurer la vitesse… » : TxPix se mesure pendant 20 s pendant qu'on s'en sert (retard des
  clics, temps de chaque tâche d'affichage, décodeur, ouverture des fenêtres, système, écran) ;
  « Copier le rapport » pour l'envoyer à F4GOP.
- Envoi texte, carte des Rx OK et Sites des stations sont gardés cachés au lieu d'être refaits :
  la deuxième ouverture est immédiate (animation et relecture arrêtées tant qu'ils sont cachés).
- Décodeur : si le PC a pris du retard, les paquets de son en attente sont traités d'un coup, et
  l'affichage reprend la main entre deux paquets (clics plus rapides pendant l'écoute).
- Site web : l'étiquette des images émises (« émise par ») suit la langue du programme.

## Version 0.44.2 — curseur visible
- Le curseur (la petite barre qui clignote) des zones de texte (bulles, carte QSL…) prend la
  couleur du texte : depuis la 0.44, il était noir sur fond sombre, donc invisible.
- Nouvel essai automatique avant chaque publication : curseur visible sur le fond.

## Version 0.44.1 — correction : images impossibles à charger
- Si le texte inclus sur l'image (« Txt inclus ») contenait un retour à la ligne, plus aucune
  image ne se chargeait (« can't measure length of multiline text »). Les retours à la ligne
  deviennent des espaces, et la touche Entrée n'ajoute plus de ligne dans « Envoi texte ».
- Nouvel essai automatique avant chaque publication : image avec un texte inclus sur deux lignes.

## Version 0.44 — messages avec accusé de réception
- Nouvelle fenêtre « Envoi texte », comme HFImage : texte (65 caractères), CQ, 73, « Inclure ce
  texte avec l'image », « Envoyer le texte seul », et le tableau « Messages envoyés — reçus par »
  (heure, message, stations qui l'ont reçu avec leur S/N ; vert dès le premier accusé ;
  double-clic : le message en entier). Les 50 derniers messages sont gardés.
- Quand TxPix décode un message, il renvoie tout de suite un accusé à l'émetteur par Internet
  (sans émettre). Le journal indique « Message reçu par F5PTY (−1 dB) ». Les stations en 0.44
  ou plus renvoient l'accusé.

## Version 0.43.5 — barre de la carte
- Carte des Rx OK : la période et les cases « Stations en ligne » / « Stations entendues aussi »
  passent sur une deuxième ligne ; plus rien n'est coupé, quelle que soit la langue.

## Version 0.43.4 — supprimer des images
- Clic droit sur une image des « 30 dernières RX » ou « 30 dernières TX » : « Supprimer cette
  image » et « Vider la liste RX… / TX… » (toutes les images de ce dossier). Une question est
  posée avant ; l'effacement est définitif. Les images déjà en ligne ne sont pas touchées.

## Version 0.43.3 — soutenir TxPix
- Roue crantée ⚙ → « Soutenir TxPix (don)… » : ouvre la page PayPal de F4GOP (comme HFImage).
  TxPix reste gratuit.

## Version 0.43.2 — on voit que TxPix écoute
- Après une émission, ou 2 min après la dernière annonce, la ligne sous les voyants indique
  « En écoute depuis 09:30 · 1 min 35 · dernière : M7WUV 09:28 » (le compteur avance) : la
  dernière image reste affichée, mais on voit que la réception continue.
- Le voyant « Signal » clignote tant qu'il y a du son sur la fréquence centrale.
- Journal : durée du téléchargement de chaque image reçue, et durée du dépôt et de la
  vérification de votre image avant l'émission.

## Version 0.43.1 — poste partagé avec HFImage, sites TxPix seulement
- **Poste partagé avec HFImage** : si le port COM du poste est déjà ouvert par HFImage et
  qu'HFImage partage le poste (Réglages → Poste → « Partager le poste », port 4532), TxPix passe
  tout seul par lui (fréquence, QSY, PTT par CAT) ; le journal l'indique. Nouveau bouton
  « Utiliser le poste d'HFImage » dans Réglages → Poste pour le régler d'un clic. Avant d'émettre,
  TxPix attend que le poste ait fini une émission d'HFImage (3 min au plus).
- **Sites des stations** : TxPix envoie aussi sur votre site un fichier « txpix1 » (dernière
  image reçue PAR TxPix ; « image1 » reste pour Digi-Sites, qu'HFImage écrit aussi). Seule cette
  adresse est annoncée : la fenêtre ne montre plus les réceptions d'HFImage. Les stations en 0.43
  n'y apparaissent qu'après leur mise à jour.

## Version 0.43 — carte des Rx OK, sites des stations
- **Carte des stations** : d'origine, elle ne montre plus que les stations qui ont décodé votre
  image (Rx OK) ; nouvelle période « Dernière image » (d'origine) qui ne garde que les Rx OK de
  la dernière image envoyée. « Stations en ligne » et « Stations entendues aussi » restent au
  choix (décochées d'origine). Le GIF « Coller en TX » montre la même chose.
- **Sites des stations…** (⚙ et clic droit sur la liste Stations), comme HFImage : la dernière
  image mise en ligne par chaque station TxPix, relue toutes les minutes, avec la distance ;
  « Ajouter une station… » pour le site d'une station HFImage ou EasyPal. Votre propre site est
  annoncé aux autres quand « Site web / Digi-Sites » est activé.
- **Clic droit sur la liste Stations** : Carte des stations…, Sites des stations…, Aller sur la
  fréquence de cette station (par CAT), Vider la liste des stations.

## Version 0.42 — correction importante de la réception
- **Réception réparée** : depuis la 0.37, avec « Coupe-QRM à la réception » coché (réglage
  d'origine), TxPix ne décodait plus aucune trame venant de la carte son (le coupe-QRM donnait
  parfois un paquet vide au décodeur, qui se déréglait). Corrigé ; mesures dans la vraie chaîne
  (48 kHz, par paquets) : sans QRM, 100 % à −3 dB avec ou sans coupe-QRM ; porteuse 10 dB plus
  forte que le signal : 0 % sans, 100 % avec.
- Nouveau test automatique de la vraie chaîne de réception avant chaque publication.

## Version 0.41 — cartes son sans doublons, 1500 Hz
- Cartes son : chaque carte n'apparaît plus qu'une fois, en MME (conseillé pour les Kenwood), sans
  « Mappeur de sons Microsoft » ni « Pilote de capture audio principal ». Case « Afficher tous les
  pilotes » pour revoir DirectSound, WASAPI et WDM-KS. Une carte choisie dans un autre pilote est
  retrouvée en MME (noté dans le Journal).
- Fréquence centrale : TxPix repart à **1500 Hz** à chaque lancement (le décodeur ne cherche qu'à
  ±190 Hz autour) ; bouton « 1500 Hz » et case « Garder au prochain lancement » dans Réglages → Station.

## Version 0.40 — mode d'emploi PDF
- **Mode d'emploi** illustré en PDF, en français et en anglais (13 pages) : roue crantée ⚙ →
  « Mode d'emploi (PDF) » (français si TxPix est en français, sinon anglais). Aussi sur GitHub :
  `src/TxPix_mode_emploi.pdf` et `src/TxPix_user_manual_EN.pdf`.
- Textes « À propos » et « Ouvrir » traduits.

## Version 0.39 — renvoyer une image
- « 30 dernières RX » : clic droit → **Renvoyer cette image en TX** : l'image reçue devient
  l'image à émettre, entière et telle quelle (GIF animé compris), sous votre indicatif.
- « 30 dernières TX » : nouveau menu du clic droit : **Renvoyer cette image en TX** (une station
  l'a ratée) et **Afficher**.

## Version 0.38 — carte au premier plan, carte animée à envoyer
- La carte des Rx OK s'ouvre au premier plan (et revient devant si on reclique sur « Carte »).
- Bouton **Coller en TX** dans la carte : la carte animée (arcs vers chaque station, points qui
  pulsent, couleurs selon le report, bandeau « Rx OK — indicatif — date — n stations ») devient un
  GIF animé, mis dans l'onglet TX, prêt à émettre (logo, texte, bulles possibles). Environ 240 ko
  pour 8 stations.

## Version 0.37 — coupe-QRM à la réception, test de la carte son
- **Coupe-QRM à la réception** (comme HFImage, réglé pour la trame GMSK de TxPix) : les raies
  étroites dans la bande (porteuses, « birdies », CW) sont mesurées et soustraites, et tout ce qui
  est hors de la bande est effacé. Réglages → Carte son → « Coupe-QRM à la réception ». Mesures au
  banc d'essai (AWGN, S/N +3 dB, 20 essais) : porteuse 10 dB plus forte que le signal 0 → 95 % ;
  deux birdies 0 → 95 % ; CW manipulée 10 → 65 % ; sans QRM, rien ne change.
- Carte son : boutons **Actualiser** (relit les cartes son sans relancer TxPix) et **Tester la
  sortie (1 kHz)** (2 s au niveau d'émission, sans PTT), et l'aide Kenwood (USB Audio CODEC, MME, ALC).

## Version 0.36 — listes Stations et Rx OK comme HFImage
- Liste **Stations** : « Stations (n) - fréquence », votre ligne en tête une fois connecté, puis
  toutes les stations par ordre alphabétique : ● en ligne (avec leur fréquence), ○ entendue par
  radio, * en émission (en rouge), IMG / TXT / OK = ce que vous avez reçu d'elle ; colonnes alignées ;
  stations entendues il y a plus de 30 min en grisé ; légende sous les listes.
- Liste **Rx OK** : une ligne par station, « indicatif  report  prénom », en couleur selon le report.
- **Prénom** dans Réglages → Station (repris d'HFImage), envoyé avec la présence Internet.
- Clic sur une station : son détail dans le Journal (prénom, en ligne, fréquence, locator, heure,
  S/N, « a reçu votre image »). Journal : « En ligne : F1ABC (JN18) — 7,058 MHz » à chaque arrivée.

## Version 0.35 — stations en ligne, fenêtre Réception agrandissable
- **Stations en ligne** (comme HFImage / EasyPal) : chaque TxPix ouvert se signale par Internet
  (indicatif, locator, fréquence, réception / émission) sur des serveurs MQTT publics ; voyant
  « 12 en ligne » en haut, stations en ligne en tête de la liste Stations (● vert, rouge en émission,
  avec leur fréquence), et sur la carte (case « Stations en ligne »). Réglages → « Internet : stations
  en ligne » : serveur, port, Appliquer, état de la connexion.
- **Rx OK par Internet** : une image bien reçue prévient tout de suite l'émetteur par Internet, sans
  émettre ; il arrive dans sa liste Rx OK même si la trame radio est perdue.
- **Fenêtre Réception** : tableau Mode / Largeur / Débit… recentré et adapté à la police choisie,
  indicatif du correspondant en gros et en couleur, hauteur réglable à la souris (barre en dessous) :
  la vignette grandit avec, et passe sous le tableau quand la fenêtre est haute.

## Version 0.34.1 — correction de la fermeture
- Windows : le message « 'NoneType' object has no attribute 'flush' » ne s'affiche plus à la fermeture.
- La fabrication GitHub essaie maintenant aussi la vraie fermeture du programme avant de le publier.

## Version 0.34 — plus rapide à l'ouverture, demande avant de fermer
- **Ouverture bien plus rapide** : la grosse bibliothèque scipy (46 Mo) est retirée, ses quelques
  filtres sont refaits en numpy ; le programme passe de 62 à 38 Mo à télécharger. Décodage vérifié
  au banc d'essai : aussi bon qu'avant à tous les S/N.
- Les onglets Réglages et Simulation ne sont dessinés qu'au premier clic.
- Le Journal indique le temps d'ouverture (« TxPix prêt en … s »).
- **Fermeture comme HFImage** : la croix demande « Fermer TxPix ? » (Réglages → « Demander avant de
  fermer ») ; pendant une émission, TxPix propose de l'arrêter et attend que le PTT soit relâché.
  La fenêtre disparaît tout de suite, la carte son est coupée net et le programme se termine sans attendre.
- Textes de la 0.33 (dossier, mises à jour) traduits dans les 7 langues.

## Version 0.33 — GitHub, mise à jour automatique, dossier au choix
- TxPix est publié sur GitHub : Windows 10 / 11, Windows 7 / 8 et Linux, fabriqués et vérifiés
  automatiquement à chaque version.
- **Mise à jour automatique** (comme HFImage) : un bandeau annonce la nouvelle version ;
  « Mettre à jour » la télécharge, la vérifie (taille, SHA-256), remplace le programme et le relance.
  Réglages → « Rechercher les mises à jour au lancement », et ⚙ → « Rechercher une mise à jour ».
- **Dossier de TxPix au choix** : au premier lancement, Documents\TxPix (recommandé) ou un autre
  dossier ; modifiable dans Réglages (les fichiers sont recopiés). L'ancien dossier
  C:\Users\<nom>\TxPix est repris tout seul.

## Version 0.32 — traduction des messages reçus
- Les messages reçus sont traduits dans la langue de TxPix (Google, puis MyMemory) ; l'original
  reste affiché, la traduction en bleu dessous. Réglages → « Traduire les messages reçus ».

## Version 0.31 — 7 langues
- Français, English, Deutsch, Español, Italiano, 中文, Русский (Réglages → Apparence → Langue).

## Version 0.30 — DATA auto
- Le poste passe en LSB-DATA / USB-DATA juste avant l'émission, puis revient (vérifié par le CAT).

## Version 0.29 — GIF animés et image TX à la souris
- GIF animés joués à l'écran et toujours émis animés ; éditeur à la souris sur l'image TX
  (logo, images incrustées, bulles) ; bandeau défilant et émoticônes animées corrigés.

## Version 0.28 — dédicace
- TxPix est dédié à Richard B. Come, W3WVG.

## Version 0.27 — GMSKPix devient TxPix
- Nouveau nom ; réglages, images et fichiers WAV de GMSKPix repris.

## Version 0.26 — fenêtre WAVE comme HFImage
## Version 0.25 — roue crantée ⚙ et Texte waterfall
## Version 0.24 — Image du correspondant, Logo et Bulles comme HFImage
## Version 0.23 — plus rapide
- Programme en dossier (ouverture et fermeture rapides), interface plus réactive, halo de la
  fréquence et fermeture corrigés.
## Version 0.22 — logo dessiné et icône
## Version 0.21 — cascade
- Votre trame visible pendant l'émission ; plus de cascade jaune au retour en réception.
## Version 0.20 — carte animée des Rx OK, locator dans les trames
## Version 0.19 — Apparence comme HFImage
## Version 0.18 — Site web / Digi-Sites
## Version 0.17 — fenêtre de réception mieux centrée
## Version 0.16 — séparateur réglable Stations / Rx OK
