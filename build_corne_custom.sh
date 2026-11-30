# This is building not in container
#cd ../zmk/app
#west build -p -d ../build/right  -b nice_nano.zmk -- -DZMK_CONFIG="/home/diorite/GitHub/zmk-config/config" -DSHIELD="corne_right nice_view_adapter nice_view" -Wno-dev
#west build -p -d ../build/left   -b nice_nano.zmk -- -DZMK_CONFIG="/home/diorite/GitHub/zmk-config/config" -DSHIELD="corne_left nice_view_adapter nice_view" -Wno-dev
 
# This is building in container

cd ../zmk/app
west build -p -d /workspaces/zmk_build/corne_right  -b nice_nano//zmk -- -DZMK_CONFIG="/workspaces/zmk-config/config" -DSHIELD="corne_right nice_view_adapter nice_view_custom" -Wno-dev -DZMK_EXTRA_MODULES="/workspaces/zmk-config"
west build -p -d /workspaces/zmk_build/corne_left   -b nice_nano//zmk -- -DZMK_CONFIG="/workspaces/zmk-config/config" -DSHIELD="corne_left nice_view_adapter nice_view_custom" -Wno-dev -DZMK_EXTRA_MODULES="/workspaces/zmk-config"
# Copy the firmware files to the shared folder
mkdir -p /workspaces/zmk_builds/corne_right
mkdir -p /workspaces/zmk_builds/corne_left
cp /workspaces/zmk_build/corne_right/zephyr/zmk.uf2 /workspaces/zmk_builds/corne_right/zmk.uf2
cp /workspaces/zmk_build/corne_left/zephyr/zmk.uf2 /workspaces/zmk_builds/corne_left/zmk.uf2