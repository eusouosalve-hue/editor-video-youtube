cd "$(dirname "$0")"   # rode de dentro da pasta do projeto
for i in $*; do d=hf/c$(printf %02d $i); (cd $d && hyperframes render -w 2 --fps 30 -q high -o ../../seg_$(printf %02d $i).mp4 > ../../log/r_$i.txt 2>&1); tail -3 log/r_$i.txt | cut -c1-140; done
