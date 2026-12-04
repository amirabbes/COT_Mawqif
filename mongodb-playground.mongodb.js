/* global use, db */
// ============================================================================
// Mawqif — MongoDB Playground (Extension VS Code : MongoDB for VS Code)
// ============================================================================
// Utilisation :
//   1. Connectez-vous à MongoDB dans la barre latérale (icône feuille MongoDB) :
//      mongodb://mawqif:<MONGO_PASSWORD>@localhost:27017/cot_db?authSource=admin
//   2. Ouvrez ce fichier et cliquez sur le bouton ▶ "Run" en haut à droite.
//   3. Le panneau de résultat affiche l'état complet de toutes les collections.

use('cot_db');

const collections = db.getCollectionNames().sort();

const summary = {};
for (const name of collections) {
  const col = db.getCollection(name);
  const count = col.countDocuments({});
  // Affiche les 5 documents les plus récents en masquant les champs de mots de passe éventuels
  const latest = col
    .find({}, { password: 0, passwordHash: 0, salt: 0 })
    .sort({ _id: -1 })
    .limit(5)
    .toArray();

  summary[name] = {
    totalDocuments: count,
    latestDocuments: latest,
  };
}

({
  database: db.getName(),
  timestamp: new Date().toISOString(),
  collectionCount: collections.length,
  collections: summary,
});
