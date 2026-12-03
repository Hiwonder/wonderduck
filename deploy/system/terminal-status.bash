# BEGIN terminal status
case $- in
  *i*)
    if [ -r "$HOME/wonderduck/scripts/diagnostics/terminal-status.py" ]; then
      python3 "$HOME/wonderduck/scripts/diagnostics/terminal-status.py"
    fi
    ;;
esac
# END terminal status
