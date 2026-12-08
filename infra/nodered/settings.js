// Réglages Node-RED de la passerelle Mawqif (monté en lecture seule dans le conteneur : /data/settings.js).
// Les flux sont dans infra/nodered/flows/ (versionnés) ; l'éditeur y enregistre directement.
const fs = require("fs");
const path = require("path");

// Identifiants du broker : écrits à chaque démarrage depuis l'environnement (MQTT_USER, MQTT_PASSWORD, comme le
// fichier .env) dans /data/flows_cred.json, c'est-à-dire dans le volume Docker : aucun secret dans le dépôt.
fs.writeFileSync(path.join(__dirname, "flows_cred.json"), JSON.stringify({
    broker: { user: process.env.MQTT_USER || "", password: process.env.MQTT_PASSWORD || "" },
}, null, 2));

module.exports = {
    flowFile: "flows/flows.json",
    // Identifiants régénérés à chaque démarrage (voir plus haut) : inutile de les chiffrer avec une clé de plus.
    credentialSecret: false,
    flowFilePretty: true,
    uiPort: process.env.PORT || 1880,
    // Éditeur protégé par mot de passe si NODERED_ADMIN_HASH est défini (hash bcrypt :
    //   docker compose run --rm nodered node-red admin hash-pw). Le port n'est exposé que sur la machine locale.
    adminAuth: process.env.NODERED_ADMIN_HASH ? {
        type: "credentials",
        users: [{ username: "admin", password: process.env.NODERED_ADMIN_HASH, permissions: "*" }],
    } : undefined,
    diagnostics: { enabled: false },
    runtimeState: { enabled: false },
    telemetry: { enabled: false },
    logging: { console: { level: "info", metrics: false, audit: false } },
    editorTheme: { projects: { enabled: false }, tours: false },
    functionExternalModules: false,
};
