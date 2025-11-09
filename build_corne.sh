# This is building not in container
#cd ../zmk/app
#west build -p -d ../build/right  -b nice_nano_v2 -- -DZMK_CONFIG="/home/diorite/GitHub/zmk-config/config" -DSHIELD="corne_right nice_view_adapter nice_view" -Wno-dev
#west build -p -d ../build/left   -b nice_nano_v2 -- -DZMK_CONFIG="/home/diorite/GitHub/zmk-config/config" -DSHIELD="corne_left nice_view_adapter nice_view" -Wno-dev
 
# This is building in container
cd ../zmk/app
west build -p -d /workspaces/zmk_builds/corne_right  -b nice_nano_v2 -- -DZMK_CONFIG="/workspaces/zmk-config/config" -DSHIELD="corne_right nice_view_adapter nice_view" -Wno-dev
west build -p -d /workspaces/zmk_builds/corne_left   -b nice_nano_v2 -- -DZMK_CONFIG="/workspaces/zmk-config/config" -DSHIELD="corne_left nice_view_adapter nice_view" -Wno-dev