execute if entity @s[nbt={Facing:0b}] run return 0
execute unless block ~ ~ ~ minecraft:air unless block ~ ~ ~ minecraft:cave_air unless block ~ ~ ~ minecraft:void_air run return 0
execute if entity @e[type=minecraft:interaction,distance=..0.45] run return 0

# Mount the button to the same support as the temporary frame.
execute if entity @s[nbt={Facing:1b}] run setblock ~ ~ ~ minecraft:oak_button[face=floor,powered=false]
execute if entity @s[nbt={Facing:2b}] run setblock ~ ~ ~ minecraft:oak_button[face=wall,facing=north,powered=false]
execute if entity @s[nbt={Facing:3b}] run setblock ~ ~ ~ minecraft:oak_button[face=wall,facing=south,powered=false]
execute if entity @s[nbt={Facing:4b}] run setblock ~ ~ ~ minecraft:oak_button[face=wall,facing=west,powered=false]
execute if entity @s[nbt={Facing:5b}] run setblock ~ ~ ~ minecraft:oak_button[face=wall,facing=east,powered=false]
execute unless block ~ ~ ~ minecraft:oak_button run return 0
summon block_display ~ ~0.5 ~ {Tags:[ket.dc],Passengers:[{Tags:[ket.dc,base],id:"minecraft:block_display",block_state:{id:"minecraft:quartz_block",properties:{}},transformation:[1.0000f,0.0000f,0.0000f,-0.5000f,0.0000f,0.0625f,0.0000f,-0.5000f,0.0000f,0.0000f,1.0000f,-0.5000f,0.0000f,0.0000f,0.0000f,1.0000f]},{Tags:[ket.dc,base],id:"minecraft:block_display",block_state:{id:"minecraft:quartz_block",properties:{}},transformation:[0.8750f,0.0000f,0.0000f,-0.4375f,0.0000f,0.0626f,0.0000f,-0.4375f,0.0000f,0.0000f,0.8750f,-0.4375f,0.0000f,0.0000f,0.0000f,1.0000f]},{Tags:[ket.dc,case],id:"minecraft:block_display",block_state:{id:"minecraft:glass",properties:{}},transformation:[0.7500f,0.0000f,0.0000f,-0.3750f,0.0000f,0.7500f,0.0000f,-0.3750f,0.0000f,0.0000f,0.7500f,-0.3750f,0.0000f,0.0000f,0.0000f,1.0000f]},{Tags:[ket.dc,"item"],id:"minecraft:item_display",billboard:"vertical",item_display:"fixed",transformation:[0.6250f,0.0000f,0.0000f,0.0000f,0.0000f,0.6250f,0.0000f,0.0000f,0.0000f,0.0000f,0.6250f,0.0000f,0.0000f,0.0000f,0.0000f,1.0000f]}]}
summon minecraft:interaction ~ ~0.12 ~ {Tags:["ket.dc"],width:0.75f,height:0.75f}
return 1
