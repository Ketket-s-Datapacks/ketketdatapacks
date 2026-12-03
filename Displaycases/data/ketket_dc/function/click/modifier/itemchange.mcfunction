execute align xyz unless function ketket_dc:click/modifier/ondisplaymode run return 0

execute if data entity @s SelectedItem run playsound minecraft:entity.item_frame.add_item ambient @s ~ ~ ~ 1 2
execute if data entity @s SelectedItem run function ketket_dc:click/modifier/update_button {powered:"true",pulse:"minecraft:redstone_torch"}

execute unless data entity @s SelectedItem run playsound minecraft:entity.item_frame.remove_item ambient @s ~ ~ ~ 1 1
execute unless data entity @s SelectedItem run function ketket_dc:click/modifier/update_button {powered:"false",pulse:"minecraft:air"}

execute align xyz if data entity @e[type=minecraft:item_display,tag=ket.dc,tag=item,dx=0,dy=0,dz=0,limit=1] item.id run function ketket_dc:click/modifier/return_item with entity @e[type=minecraft:item_display,tag=ket.dc,tag=item,dx=0,dy=0,dz=0,limit=1]
execute align xyz if data entity @s SelectedItem run data modify entity @e[type=minecraft:item_display,tag=ket.dc,tag=item,dx=0,dy=0,dz=0,limit=1] item set from entity @s SelectedItem
execute align xyz unless data entity @s SelectedItem run data remove entity @e[type=minecraft:item_display,tag=ket.dc,tag=item,dx=0,dy=0,dz=0,limit=1] item

item replace entity @s weapon.mainhand with air
