# Run from the corner of the clicked case's block so adjacent cases stay separate.
execute if entity @e[tag=ket.dc,tag=display,dx=0,dy=0,dz=0] run return run function ketket_dc:click/modifier/ondisplaymode
execute as @e[type=minecraft:item_display,tag=ket.dc,tag=item,dx=0,dy=0,dz=0,limit=1] if data entity @s item.id at @s run return run function ketket_dc:click/modifier/displaymode with entity @s
