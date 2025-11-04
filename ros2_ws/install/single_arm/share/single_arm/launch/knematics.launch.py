from launch import LaunchDescription
from launch_ros.actions import Node
from launch.actions import DeclareLaunchArgument
from launch.substitutions import LaunchConfiguration
from launch.actions import IncludeLaunchDescription
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch_ros.substitutions import FindPackageShare
from launch.substitutions import PathJoinSubstitution



def generate_launch_description():
    return LaunchDescription([
        DeclareLaunchArgument(
            'group_name',
            default_value='right_arm',
            description='MoveIt group name for kinematics'
        ),
        DeclareLaunchArgument(
            'end_effector_link',
            default_value='openarm_link7',
            description='End effector link name'
        ),
        DeclareLaunchArgument(
            'update_rate',
            default_value='2.0',
            description='Update rate for kinematics calculation'
        ),
                # 启动现有的 MoveIt 配置
        IncludeLaunchDescription(
            PythonLaunchDescriptionSource([
                PathJoinSubstitution([
                    FindPackageShare('single_arm'),  # 你的 MoveIt 配置包名
                    'launch',
                    'demo.launch.py'
                ])
            ]),
            launch_arguments={
                'use_sim_time': 'false',
                'db': 'false'
            }.items()
        ),

        Node(
            package='single_arm',
            executable='kinematics_analyzer',
            name='kinematics_analyzer',
            output='screen',
            parameters=[{
                'group_name': LaunchConfiguration('group_name'),
                'end_effector_link': LaunchConfiguration('end_effector_link'),
                'update_rate': LaunchConfiguration('update_rate')
            }]
        )
    ])

# from launch import LaunchDescription
# from launch_ros.actions import Node
# from launch.actions import DeclareLaunchArgument
# from launch.substitutions import LaunchConfiguration

# def generate_launch_description():
#     return LaunchDescription([
#         DeclareLaunchArgument(
#             'group_name',
#             default_value='right_arm',  # 正确的规划组名称
#             description='MoveIt group name for kinematics'
#         ),
#         DeclareLaunchArgument(
#             'end_effector_link',
#             default_value='openarm_link7',  # 根据SRDF修改为正确的末端链接
#             description='End effector link name'
#         ),
#         DeclareLaunchArgument(
#             'update_rate',
#             default_value='2.0',
#             description='Update rate for kinematics calculation'
#         ),
        
#         Node(
#             package='single_arm',
#             executable='kinematics_analyzer',
#             name='kinematics_analyzer',
#             output='screen',
#             parameters=[{
#                 'group_name': LaunchConfiguration('group_name'),
#                 'end_effector_link': LaunchConfiguration('end_effector_link'),
#                 'update_rate': LaunchConfiguration('update_rate')
#             }]
#         )
#     ])

