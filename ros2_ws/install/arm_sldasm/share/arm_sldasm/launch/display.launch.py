from launch import LaunchDescription
from launch_ros.actions import Node
from launch.actions import DeclareLaunchArgument
from launch.substitutions import LaunchConfiguration
import os
from ament_index_python.packages import get_package_share_directory


def generate_launch_description():
    # 获取包的 share 目录路径
    pkg_share = get_package_share_directory('arm_sldasm')  # 注意改成你的包名，如 arm_sldasm

    # 默认 URDF 文件路径（假设放在 urdf/arm.SLDASM.urdf）
    default_urdf_path = os.path.join(pkg_share, 'urdf', 'arm.SLDASM.urdf')

    # 默认 RViz 配置文件路径（假设放在 urdf.rviz）
    default_rviz_config_path = os.path.join(pkg_share, 'urdf.rviz')

    # 声明一个可选的 launch 参数（比如 model，虽然你原文件中未使用，但保留兼容性）
    model_arg = DeclareLaunchArgument(
        name='model',
        default_value='',
        description='Optional: Path to robot URDF file'
    )

    # 启动 joint_state_publisher_gui 节点
    joint_state_publisher_gui_node = Node(
        package='joint_state_publisher_gui',
        executable='joint_state_publisher_gui',
        name='joint_state_publisher_gui'
    )

    # 启动 robot_state_publisher 节点
    robot_state_publisher_node = Node(
        package='robot_state_publisher',
        executable='robot_state_publisher',
        name='robot_state_publisher',
        parameters=[{'robot_description': open(default_urdf_path, 'r').read()}]
    )

    # 启动 rviz2 节点
    rviz_node = Node(
        package='rviz2',
        executable='rviz2',
        name='rviz2',
        arguments=['-d', default_rviz_config_path]
    )

    # 返回所有节点和参数定义
    return LaunchDescription([
        model_arg,
        joint_state_publisher_gui_node,
        robot_state_publisher_node,
        rviz_node
    ])