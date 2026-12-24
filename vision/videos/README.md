# Vidéos de test

Ce dossier est monté dans le conteneur `vision` (`/videos`). Son contenu n'est **pas** suivi par git : les vidéos
montrent de vraies plaques d'immatriculation.

- `demo.mp4` : vidéo de démonstration, à fabriquer avec `../entrainement/video_demo.py` (photos du jeu de test).
- Vidéos filmées au téléphone : les déposer ici, puis `VISION_SOURCE=/videos/<fichier>.mp4` dans `.env`.
  Conseils : caméra fixe à hauteur de plaque, voiture qui avance vers la caméra, plaque d'au moins ~120 pixels de
  large. Filmer aussi de nuit et sous la pluie.
