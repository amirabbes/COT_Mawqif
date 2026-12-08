# Règlement et tarifs des parkings Mawqif

Document de référence de l'assistant. Il reprend les règles réellement appliquées par le backend
(AccessRules, ReservationManager, AccessManager). Toute modification d'une règle dans le code doit être
reportée ici, sinon l'assistant donnera une information fausse. Les commentaires « mots-clés » aident seulement
la recherche : ils ne sont jamais montrés au modèle ni à l'automobiliste.

## Tarifs
<!-- mots-clés : prix, coût, payer, paiement, gratuit, gratuitement, minutes gratuites, combien, montant, heure, rester -->

Le stationnement coûte 2 dinars (2 TND) par heure commencée.
Les 15 premières minutes sont gratuites : une voiture qui ressort en 15 minutes ou moins ne paie rien.
Au-delà, chaque heure commencée est due en entier. Exemples : 16 minutes coûtent 2 dinars, 1 heure coûte
2 dinars, 1 heure et 1 minute coûtent 4 dinars, 2 heures coûtent 4 dinars, 2 heures et 10 minutes coûtent
6 dinars, 3 heures coûtent 6 dinars.
Le montant est calculé automatiquement à la sortie, à partir de l'heure d'entrée et de l'heure de sortie
lues par la caméra. Le même tarif s'applique avec ou sans réservation.

## Entrée sans ticket
<!-- mots-clés : entrer, accès, ouverture, la barrière s'ouvre, plaque reconnue, caméra -->

Il n'y a pas de ticket : la caméra de l'entrée lit la plaque d'immatriculation et le système décide seul.
La barrière s'ouvre si l'une de ces conditions est remplie :
- la plaque a une réservation en cours dans ce parking (accepté dès 15 minutes avant le début de la réservation) ;
- il reste une place libre qui n'est pas gardée pour une réservation.
Une réservation est consommée à l'entrée : elle ne sert qu'une fois.

## Refus d'entrée
<!-- mots-clés : barrière fermée, ne s'ouvre pas, pas ouverte, bloqué, refusé, refus, pourquoi, problème, complet -->

L'entrée est refusée dans ces cas :
- le parking est complet, ou les places restantes sont gardées pour des réservations en cours ;
- la plaque est illisible (plaque sale, masquée ou abîmée) ;
- la plaque est sur la liste noire de l'exploitant ;
- la même plaque est déjà enregistrée à l'intérieur du parking (cela peut signaler une plaque clonée).
Chaque refus est enregistré et l'exploitant est alerté. Pour un refus qui semble injustifié, il faut contacter
l'exploitant du parking : lui seul peut vérifier la situation et ouvrir la barrière manuellement.

## Sortie
<!-- mots-clés : sortir, quitter, partir, payer à la sortie -->

À la sortie, la caméra relit la plaque, le système calcule la durée et le montant, puis la barrière s'ouvre.
La barrière de sortie s'ouvre toujours : une voiture n'est jamais retenue à l'intérieur.

## Réservations
<!-- mots-clés : réserver, réservation, annuler, à l'avance, durée, compte -->

Il faut un compte automobiliste pour réserver. Une réservation indique un parking, une plaque, une heure
d'arrivée et une heure de départ. Règles :
- la réservation dure au plus 24 heures ;
- elle peut être faite jusqu'à 30 jours à l'avance ;
- l'heure de départ doit être après l'heure d'arrivée et dans le futur ;
- la plaque comporte de 3 à 20 caractères : lettres, chiffres, espace et tiret (exemple : 123 TUN 4567) ;
- une même plaque ne peut pas avoir deux réservations qui se chevauchent dans le même parking ;
- un compte a au plus 5 réservations actives en même temps ;
- la réservation est refusée si le parking est déjà complet en réservations sur cette période.
Une réservation active peut être annulée par son auteur depuis l'application. Une réservation dont l'heure de
départ est passée expire automatiquement.

## Disponibilités en temps réel
<!-- mots-clés : places libres, reste-t-il des places, disponibles, complet, occupation, maintenant, carte, itinéraire, proche -->

Le nombre de places libres affiché dans l'application vient des capteurs des places et est mis à jour en direct.
L'application montre aussi la carte des parkings, la distance depuis la position de l'automobiliste (s'il la
partage) et un lien d'itinéraire.

## Bon stationnement
<!-- mots-clés : mal garé, deux places, marquage, se garer -->

Chaque voiture doit occuper une seule place, dans les limites du marquage. Une voiture mal garée (sur deux places
ou de travers) est détectée par la caméra intérieure et signalée à l'exploitant avec une alerte horodatée.

## Liste noire
<!-- mots-clés : plaque bloquée, interdite, bannie -->

L'exploitant peut placer une plaque sur la liste noire, avec un motif. Une plaque sur liste noire est refusée à
l'entrée de tous les parkings Mawqif. Seul l'exploitant peut retirer une plaque de la liste noire.

## Sécurité et rôle de l'assistant
<!-- mots-clés : ouvre la barrière, ouvrir, action, annule, modifier, que peux-tu faire -->

La barrière est commandée uniquement par le backend, avec des commandes signées. L'assistant ne peut pas
ouvrir la barrière, annuler ou créer une réservation, ni modifier une liste ou un compte : il explique les règles
et donne les disponibilités. Pour toute action, l'automobiliste utilise l'application ou contacte l'exploitant.

## Données personnelles
<!-- mots-clés : vie privée, plaque d'une autre personne, données, confidentialité -->

Les plaques lues par les caméras sont enregistrées pour contrôler l'accès, calculer la durée et le montant, et
traiter les incidents. L'assistant ne communique jamais d'information sur la plaque, les passages ou les
réservations d'une autre personne.
