#!/usr/bin/env bash
# Mise à jour : récupère la dernière version de la branche puis relance provision.sh (recompile et redéploie).
# Lancé à distance par : aws ssm send-command --document-name mawqif-update ... (voir README).
set -Eeuo pipefail

main() {
  # shellcheck disable=SC1091
  source /etc/mawqif/aws.conf
  export AWS_DEFAULT_REGION="$REGION" HOME=/root
  cd /opt/mawqif

  local token branch
  param() { aws ssm get-parameter --name "$PREFIX/$1" --with-decryption --query Parameter.Value --output text; }
  branch="$(param repo_branch)"
  token="$(param git_token 2>/dev/null || true)"

  local git_auth=()
  if [ -n "$token" ]; then
    git_auth=(-c "http.extraHeader=Authorization: Basic $(printf 'x-access-token:%s' "$token" | base64 -w0)")
  fi

  echo ">>> $(date -Is) git pull ($branch)"
  git "${git_auth[@]}" fetch --depth 1 origin "$branch"
  git reset --hard FETCH_HEAD

  exec bash /opt/mawqif/deploy/aws/scripts/provision.sh
}

# Tout le script est lu avant exécution : git peut remplacer ce fichier pendant le pull sans conséquence.
main "$@"
exit $?
