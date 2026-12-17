# The private configuration folder outside every checkout, as bezalel/config_home.py finds it: CONFIG_HOME when set,
# else ~/.config/bezalel. Sourced; exports CONFIG_HOME.
CONFIG_HOME="${CONFIG_HOME:-$HOME/.config/bezalel}"
export CONFIG_HOME
