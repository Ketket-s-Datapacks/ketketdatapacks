# A proxy returning from an unloaded chunk may find a replacement already at the cushion.
$execute unless entity @s[distance=..0] if entity @e[type=minecraft:interaction,tag=mob_cushions.proxy,distance=..0,nbt={data:{mob_cushions:{cushion:$(cushion)}}},limit=1] run return run kill @s
execute unless entity @s[distance=..0] run teleport @s ~ ~ ~

$execute if data entity @s interaction.timestamp run function mob_cushions:proxy/click {cushion:$(cushion)}
execute unless entity @a[gamemode=!spectator,tag=!mob_cushions.wait_for_release,distance=..6,nbt=!{Health:0.0f},predicate=mob_cushions:can_toggle,limit=1] run return run kill @s
return 1
