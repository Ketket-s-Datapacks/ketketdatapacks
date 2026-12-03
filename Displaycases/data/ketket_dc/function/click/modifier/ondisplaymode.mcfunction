# Restore one stack and then remove all floating parts in this case, including old duplicates.
execute unless entity @e[type=minecraft:item_display,tag=ket.dc,tag=item,dx=0,dy=0,dz=0] run return 0
execute unless data entity @e[type=minecraft:item_display,tag=ket.dc,tag=item,dx=0,dy=0,dz=0,limit=1] item.id if entity @e[type=minecraft:item,tag=ket.dc,tag=display,dx=0,dy=0,dz=0] run data modify entity @e[type=minecraft:item_display,tag=ket.dc,tag=item,dx=0,dy=0,dz=0,limit=1] item set from entity @e[type=minecraft:item,tag=ket.dc,tag=display,dx=0,dy=0,dz=0,sort=nearest,limit=1] Item
execute unless data entity @e[type=minecraft:item_display,tag=ket.dc,tag=item,dx=0,dy=0,dz=0,limit=1] item.id if entity @e[type=minecraft:item,tag=ket.dc,tag=display,dx=0,dy=0,dz=0] run return 0
kill @e[type=minecraft:item,tag=ket.dc,tag=display,dx=0,dy=0,dz=0]
kill @e[type=minecraft:item_display,tag=ket.dc,tag=display,dx=0,dy=0,dz=0]
return 1
