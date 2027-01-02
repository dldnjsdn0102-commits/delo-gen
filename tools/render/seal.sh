# 결과를 공개된 곳에서 못 열게 잠근다: seal.sh <낼 폴더> <파일…>  (여는 열쇠는 저장소에 없다)
set -e; O=$1; shift; mkdir -p "$O"; P=$(openssl rand -hex 32)
for f in "$@"; do openssl enc -aes-256-ctr -pbkdf2 -salt -pass pass:$P -in "$f" -out "$O/$(basename "$f").bin"; done
printf %s "$P" | openssl pkeyutl -encrypt -pubin -inkey "$(dirname "$0")/pub.pem" -pkeyopt rsa_padding_mode:oaep -out "$O/k.bin"
