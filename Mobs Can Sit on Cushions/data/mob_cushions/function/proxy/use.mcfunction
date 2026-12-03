# The player and cushion both come from the actual interaction record and its link.
$execute if entity @s[tag=!mob_cushions.wait_for_release,predicate=mob_cushions:can_toggle] run return run function mob_cushions:toggle {cushion:$(cushion)}

# A standing player's click can hit the shared proxy while another player is sneaking.
$execute unless predicate mob_cushions:sneaking unless predicate mob_cushions:has_vehicle if entity @e[type=minecraft:cushion,distance=..0,nbt={UUID:$(cushion)},predicate=!mob_cushions:has_passenger,limit=1] store success score #mounted mob_cushions.tick run ride @s mount @e[type=minecraft:cushion,distance=..0,nbt={UUID:$(cushion)},limit=1]
execute if score #mounted mob_cushions.tick matches 1 run playsound minecraft:entity.cushion.sit neutral @a[distance=..16] ~ ~ ~
scoreboard players reset #mounted mob_cushions.tick
