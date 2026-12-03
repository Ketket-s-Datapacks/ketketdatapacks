# Measure from the middle of the cushion's hitbox. Select the nearest eligible free mob.
$execute positioned ~ ~0.125 ~ run ride @e[type=#mob_cushions:can_sit,type=!minecraft:player,distance=..0.85,sort=nearest,limit=1,predicate=!mob_cushions:has_vehicle,predicate=!mob_cushions:has_passenger] mount @e[type=minecraft:cushion,distance=..0.125,nbt={UUID:$(UUID)},limit=1]
