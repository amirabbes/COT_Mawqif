# Questions fréquentes

Réponses courtes aux questions les plus posées. Un petit modèle (llama3.2:3b) répond mieux à partir d'une réponse
courte et directe qu'à partir d'une longue section. Chaque réponse reprend une règle de reglement.md, vérifiée dans
le code du backend (AccessRules, AccessManager, ReservationManager) : les deux fichiers doivent rester d'accord.

## Faut-il un ticket pour entrer ?
<!-- mots-clés : ticket, badge, carte, entrer, entrée, besoin -->
Non, aucun ticket n'est nécessaire. La caméra de l'entrée lit la plaque d'immatriculation et la barrière s'ouvre
automatiquement si une place est libre ou si la plaque a une réservation en cours.

## Puis-je entrer avant l'heure de ma réservation ?
<!-- mots-clés : entrer avec ma réservation, en avance, avant l'heure, arriver tôt, début de la réservation -->
Oui, à partir de 15 minutes avant l'heure de début de la réservation. La caméra reconnaît la plaque réservée et la
barrière s'ouvre ; la réservation est alors consommée (elle ne sert qu'une fois). Plus tôt, l'entrée est traitée
comme une entrée sans réservation : elle est acceptée seulement s'il reste une place libre non réservée.

## Que se passe-t-il quand l'heure de fin de ma réservation est passée ?
<!-- mots-clés : réservation dépassée, en retard, fin de réservation, expirée, expire, heure de départ passée -->
Une réservation dont l'heure de fin est passée expire automatiquement : elle ne garde plus de place et ne permet
plus d'entrer. Si la voiture est déjà à l'intérieur, rien ne change : elle paie à la sortie selon la durée réelle
de stationnement, au tarif normal.

## Quand et comment payer ?
<!-- mots-clés : payer, paiement, quand payer, montant, sortie, caisse -->
Le montant est calculé automatiquement à la sortie, d'après l'heure d'entrée et l'heure de sortie lues par la
caméra : 15 premières minutes gratuites, puis 2 dinars par heure commencée. La barrière de sortie s'ouvre toujours.

## La réservation coûte-t-elle plus cher ?
<!-- mots-clés : prix réservation, tarif réservation, différent, plus cher, supplément -->
Non. Le même tarif s'applique avec ou sans réservation : 15 premières minutes gratuites, puis 2 dinars par heure
commencée, calculé à la sortie.

## Que faire si la barrière refuse d'ouvrir ?
<!-- mots-clés : barrière fermée, refus, bloqué, que faire, aide, contacter -->
Les causes possibles sont : parking complet, plaque illisible, plaque sur la liste noire, ou même plaque déjà
enregistrée à l'intérieur. Il faut contacter l'exploitant du parking : lui seul peut vérifier la situation et
ouvrir la barrière manuellement. L'assistant ne peut pas ouvrir la barrière.
