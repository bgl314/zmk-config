apt install python3.12-venv
python3 -m venv .venv 
source .venv/bin/activate
pip install Pillow

python3 gen_layer_maps.py config/corne.keymap -o boards/shields/nice_view_custom/widgets/layer_maps.h --thumbs --preview preview.png
