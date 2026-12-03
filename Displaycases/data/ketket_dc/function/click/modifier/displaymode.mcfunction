$summon minecraft:item_display ~ ~-0.4 ~ {Tags:["ket.dc","display"],Passengers:[{id:"minecraft:item",NoGravity:1b,Silent:1b,Health:999s,PickupDelay:32767s,Age:-32768s,Item:$(item),Tags:["ket.dc","display"]}]}
execute align xyz if entity @e[type=minecraft:item,tag=ket.dc,tag=display,dx=0,dy=0,dz=0] run data remove entity @s item
