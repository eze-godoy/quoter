# Quoter — display a random quote on shell startup
# Source from .zshrc:  source ~/path/to/quoter/shell/quoter.zsh
if [[ $- == *i* ]] && [[ -t 1 ]]; then
  _kq_file="$HOME/.local/share/quoter/quotes"
  if [[ -s "$_kq_file" ]]; then
    if command -v fortune >/dev/null 2>&1; then
      fortune "$_kq_file" 2>/dev/null
    else
      awk -v seed="$RANDOM$$" 'BEGIN{srand(seed); RS="\n%\n"}
        {a[NR]=$0} END{if(NR>0)print a[int(rand()*NR)+1]}' "$_kq_file"
    fi
    echo
  fi
  unset _kq_file
fi
