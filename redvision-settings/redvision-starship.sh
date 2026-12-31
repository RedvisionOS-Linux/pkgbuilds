# Redvision OS: Starship prompt for interactive bash login shells
if [ -n "$BASH_VERSION" ] && [ -x /usr/bin/starship ]; then
    eval "$(starship init bash)"
fi
