# 1.0.2

Explicit --allow-shared-container exception for the old rosdev: checks that it does not hold the LIDAR port open. Without it,
global /dev is still refused.

# 1.0.1

Verification uses the configured odom_topic (/odom on robot1). Driver unchanged.
