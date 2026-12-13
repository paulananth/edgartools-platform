# The private configuration folder outside every checkout, as bezalel/config_home.py finds it: CONFIG_HOME when set,
# else ~/.config/bezalel, or ~/.config/edgartools while only that folder exists. Sourced; exports CONFIG_HOME.
if [ -z "${CONFIG_HOME:-}" ]; then
  CONFIG_HOME="$HOME/.config/bezalel"
  [ -e "$CONFIG_HOME" ] || [ ! -d "$HOME/.config/edgartools" ] || CONFIG_HOME="$HOME/.config/edgartools"
fi
export CONFIG_HOME
