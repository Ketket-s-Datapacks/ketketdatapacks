# Interaction keeps only the latest event. Ignore records carried in from unloaded chunks.
execute store result score #now mob_cushions.tick run time query gametime
execute store result score #click mob_cushions.tick run data get entity @s interaction.timestamp
scoreboard players operation #click mob_cushions.tick -= #now mob_cushions.tick
$execute if score #click mob_cushions.tick matches -1..0 on target if entity @s[type=minecraft:player,gamemode=!spectator,distance=..6,nbt=!{Health:0.0f}] run function mob_cushions:proxy/use {cushion:$(cushion)}
data remove entity @s interaction
