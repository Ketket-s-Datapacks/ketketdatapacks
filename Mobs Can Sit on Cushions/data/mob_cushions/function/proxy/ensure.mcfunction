# The vanilla box is 1 x 0.25. Extend the top and sides slightly to win client ray ties.
$execute unless entity @e[type=minecraft:interaction,tag=mob_cushions.proxy,distance=..0,nbt={data:{mob_cushions:{cushion:$(UUID)}}},limit=1] run summon minecraft:interaction ~ ~ ~ {Tags:["mob_cushions.proxy"],width:1.002f,height:0.251f,response:0b,data:{mob_cushions:{cushion:$(UUID)}}}
