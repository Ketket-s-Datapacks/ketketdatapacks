execute if items entity @s weapon.mainhand #sfswitch:switchable_tools[minecraft:lore=["Switchable Enchantment"]] if data entity @s SelectedItem.components.minecraft:enchantments.minecraft:silk_touch run return run function sfswitch:tofortune
execute if items entity @s weapon.mainhand #sfswitch:switchable_tools[minecraft:lore=["Switchable Enchantment"]] if data entity @s SelectedItem.components.minecraft:enchantments.minecraft:fortune run return run function sfswitch:tosilk

execute if items entity @s weapon.offhand #sfswitch:switchable_tools[minecraft:lore=["Switchable Enchantment"]] if data entity @s equipment.offhand.components.minecraft:enchantments.minecraft:silk_touch run return run function sfswitch:tofortunesub
execute if items entity @s weapon.offhand #sfswitch:switchable_tools[minecraft:lore=["Switchable Enchantment"]] if data entity @s equipment.offhand.components.minecraft:enchantments.minecraft:fortune run return run function sfswitch:tosilksub
