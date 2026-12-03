# Leave ambiguous or already occupied frames in the world.
tag @e[tag=dc.frame_pending,distance=0..] add dc.frame_unresolved
tag @e[tag=dc.frame_pending,distance=0..] remove dc.frame_pending
