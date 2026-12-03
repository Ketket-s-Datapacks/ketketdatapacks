execute align xyz if entity @e[type=minecraft:item_display,tag=ket.dc,tag=item,dx=0,dy=0,dz=0] unless function ketket_dc:click/modifier/ondisplaymode run return 0
execute align xyz if data entity @e[type=minecraft:item_display,tag=ket.dc,tag=item,dx=0,dy=0,dz=0,limit=1] item.id run function ketket_dc:click/modifier/return_item with entity @e[type=minecraft:item_display,tag=ket.dc,tag=item,dx=0,dy=0,dz=0,limit=1]

setblock ~ ~ ~ air
kill @e[tag=ket.dc,distance=..0.4]
loot spawn ~ ~ ~ loot ketket_dc:main
data remove entity @s attack
kill @e[distance=..1,type=item,nbt={Item:{id:"minecraft:oak_button"}},limit=1,sort=nearest]
kill @s
