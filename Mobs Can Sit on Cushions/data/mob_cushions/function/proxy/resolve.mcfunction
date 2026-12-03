# Use UUID for identity. A large teleport retires the old proxy and the discovery pass can recreate it.
$execute at @e[type=minecraft:cushion,distance=..8,nbt={UUID:$(cushion)},limit=1] run return run function mob_cushions:proxy/update {cushion:$(cushion)}
kill @s
