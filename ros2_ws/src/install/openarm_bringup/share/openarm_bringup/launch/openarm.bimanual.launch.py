# Copyright 2025 Enactic, Inc.
# Copyright 2024 Stogl Robotics Consulting UG (haftungsbeschränkt)
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

#启动OpenArm v10双手机器人系统的ROS 2启动文件，负责协调和管理机器人从硬件接口到控制器的所有组件。

import os
import xacro

from ament_index_python.packages import get_package_share_directory

from launch import LaunchDescription, LaunchContext
from launch.actions import DeclareLaunchArgument, RegisterEventHandler, TimerAction, OpaqueFunction
from launch.event_handlers import OnProcessExit
from launch.substitutions import (
    LaunchConfiguration,
    PathJoinSubstitution,
)
from launch_ros.actions import Node
from launch_ros.substitutions import FindPackageShare


def namespace_from_context(context, arm_prefix):
    # 从上下文中执行替换，获取实际的手臂前缀字符串
    arm_prefix_str = context.perform_substitution(arm_prefix)
    if arm_prefix_str:
         # 去除字符串开头可能存在的斜杠并返回
        return arm_prefix_str.strip('/')
    return None


def generate_robot_description(context: LaunchContext, description_package, description_file,
                               arm_type, use_fake_hardware, right_can_interface, left_can_interface):
    
    """使用xacro处理生成机器人描述。
        Args:
        context: LaunchContext对象,包含启动配置信息
        description_package: 描述文件所在的功能包名称
        description_file: 机器人描述文件名
        arm_type: 手臂类型配置
        use_fake_hardware: 是否使用假硬件（模拟模式）
        right_can_interface: 右侧CAN接口名称
        left_can_interface: 左侧CAN接口名称
        
        Returns:
        处理后的机器人描述XML字符串
    """

    # 从上下文中获取各个配置参数的实际值
    description_package_str = context.perform_substitution(description_package)
    description_file_str = context.perform_substitution(description_file)
    arm_type_str = context.perform_substitution(arm_type)
    use_fake_hardware_str = context.perform_substitution(use_fake_hardware)
    right_can_interface_str = context.perform_substitution(right_can_interface)
    left_can_interface_str = context.perform_substitution(left_can_interface)


    # 构建xacro文件的完整路径
    xacro_path = os.path.join(
        get_package_share_directory(description_package_str),  # 获取功能包目录
        "urdf", "robot", description_file_str  # xacro文件在urdf/robot子目录下
    )

    # 使用xacro处理文件，传入必要的参数映射
    robot_description = xacro.process_file(
        xacro_path,
        mappings={
            "arm_type": arm_type_str,           # 手臂类型
            "bimanual": "true",                 # 双手机器人配置
            "use_fake_hardware": use_fake_hardware_str,  # 硬件模拟标志
            "ros2_control": "true",             # 启用ros2_control
            "right_can_interface": right_can_interface_str,  # 右侧CAN接口
            "left_can_interface": left_can_interface_str,    # 左侧CAN接口
        }
    ).toprettyxml(indent="  ")  # 格式化为美观的XML字符串

    return robot_description

#生成机器人状态发布器和控制节点，共享机器人描述
def robot_nodes_spawner(context: LaunchContext, description_package, description_file,
                        arm_type, use_fake_hardware, controllers_file, right_can_interface, left_can_interface, arm_prefix):
    """Spawn both robot state publisher and control nodes with shared robot description."""
    namespace = namespace_from_context(context, arm_prefix)

    # 生成机器人描述URDF
    robot_description = generate_robot_description(
        context, description_package, description_file, arm_type, use_fake_hardware, right_can_interface, left_can_interface,
    )

    # 获取控制器配置文件路径
    controllers_file_str = context.perform_substitution(controllers_file)
    # 创建机器人描述参数字典
    robot_description_param = {"robot_description": robot_description}

    # 如果存在命名空间，使用命名空间版本的控制器配置文件
    if namespace:
        controllers_file_str = controllers_file_str.replace(
            "openarm_v10_bimanual_controllers.yaml", "openarm_v10_bimanual_controllers_namespaced.yaml"
        )

    # 创建机器人状态发布器节点
    robot_state_pub_node = Node(
        package="robot_state_publisher",
        executable="robot_state_publisher",
        name="robot_state_publisher",
        output="screen",
        namespace=namespace,
        parameters=[robot_description_param],
    )

    # 创建ROS2控制节点
    control_node = Node(
        package="controller_manager",
        executable="ros2_control_node",
        output="both",
        namespace=namespace,
        parameters=[robot_description_param, controllers_file_str],
    )

    return [robot_state_pub_node, control_node]


#根据robot_controller参数生成控制器
def controller_spawner(context: LaunchContext, robot_controller, arm_prefix):
    """Spawn controller based on robot_controller argument."""
    namespace = namespace_from_context(context, arm_prefix)

    # 构建控制器管理器引用路径
    # 如果有命名空间，则使用命名空间路径，否则使用全局路径
    controller_manager_ref = f"/{namespace}/controller_manager" if namespace else "/controller_manager"

    # 获取控制器类型字符串
    robot_controller_str = context.perform_substitution(robot_controller)

    # 根据控制器类型设置左右手臂的控制器名称（位置控制器和轨迹控制器）
    if robot_controller_str == "forward_position_controller":
        robot_controller_left = "left_forward_position_controller"
        robot_controller_right = "right_forward_position_controller"
    elif robot_controller_str == "joint_trajectory_controller":
        robot_controller_left = "left_joint_trajectory_controller"
        robot_controller_right = "right_joint_trajectory_controller"
    else:
        # 如果控制器类型未知，抛出错误
        raise ValueError(f"Unknown robot_controller: {robot_controller_str}")

    # 创建控制器生成器节点
    robot_controller_spawner = Node(
        package="controller_manager",
        executable="spawner",  # 使用spawner可执行文件来启动控制器
        namespace=namespace,   #设置命名空间
        arguments=[robot_controller_left,
                   robot_controller_right, "-c", controller_manager_ref],  # 参数：左右控制器名称和控制器管理器引用
    )

    return [robot_controller_spawner]


def generate_launch_description():
    """Generate launch description for OpenArm bimanual configuration.配置双臂生成启动描述"""

    # 声明启动参数
    declared_arguments = [
        DeclareLaunchArgument(
            "description_package",
            default_value="openarm_description",
            description="包含机器人URDF/xacro文件的描述包名称。",
        ),
        DeclareLaunchArgument(
            "description_file",
            default_value="v10.urdf.xacro",
            description="机器人URDF/XACRO描述文件。",
        ),
        DeclareLaunchArgument(
            "arm_type",
            default_value="v10",
            description="手臂类型(例如:v10)",
        ),
        DeclareLaunchArgument(
            "use_fake_hardware",
            default_value="false",
            description="使用模拟硬件而不是真实硬件。",
        ),
        DeclareLaunchArgument(
            "robot_controller",
            default_value="joint_trajectory_controller",
            choices=["forward_position_controller",
                     "joint_trajectory_controller"],
            description="要启动的机器人控制器类型。",
        ),
        DeclareLaunchArgument(
            "runtime_config_package",
            default_value="openarm_bringup",
            description="包含config文件夹中控制器配置的功能包。",
        ),
        DeclareLaunchArgument(
            "arm_prefix",
            default_value="",
            description="用于主题命名空间化的手臂前缀。",
        ),
        DeclareLaunchArgument(
            "right_can_interface",
            default_value="can0",
            description="右臂使用的CAN接口。",
        ),
        DeclareLaunchArgument(
            "left_can_interface",
            default_value="can1",
            description="左臂使用的CAN接口。",
        ),
        DeclareLaunchArgument(
            "controllers_file",
            default_value="openarm_v10_bimanual_controllers.yaml",
            description="要使用的控制器配置文件。可以是单个文件或以逗号分隔的文件列表。",
        ),
    ]

    # 初始化启动配置
    description_package = LaunchConfiguration("description_package")
    description_file = LaunchConfiguration("description_file")
    arm_type = LaunchConfiguration("arm_type")
    use_fake_hardware = LaunchConfiguration("use_fake_hardware")
    robot_controller = LaunchConfiguration("robot_controller")
    runtime_config_package = LaunchConfiguration("runtime_config_package")
    controllers_file = LaunchConfiguration("controllers_file")
    rightcan_interface = LaunchConfiguration("right_can_interface")
    left_can_interface = LaunchConfiguration("left_can_interface")
    arm_prefix = LaunchConfiguration("arm_prefix")

    # 构建控制器配置文件的完整路径
    controllers_file = PathJoinSubstitution(
        [FindPackageShare(runtime_config_package), "config",
         "v10_controllers", controllers_file]
    )

    # 创建机器人节点生成器的不透明函数
    robot_nodes_spawner_func = OpaqueFunction(
        function=robot_nodes_spawner,
        args=[description_package, description_file, arm_type,
              use_fake_hardware, controllers_file, rightcan_interface, left_can_interface, arm_prefix]
    )

    # 构建RViz配置文件的完整路径
    rviz_config_file = PathJoinSubstitution(
        [FindPackageShare(description_package), "rviz",
         "bimanual.rviz"]
    )

    # 创建RViz节点
    rviz_node = Node(
        package="rviz2",
        executable="rviz2",
        name="rviz2",
        output="log",
        arguments=["-d", rviz_config_file],
    )

    # 关节状态广播器生成器
    joint_state_broadcaster_spawner = OpaqueFunction(
        function=lambda context: [Node(
            package="controller_manager",
            executable="spawner",
            namespace=namespace_from_context(context, arm_prefix),
            arguments=["joint_state_broadcaster",
                       "--controller-manager",
                       f"/{namespace_from_context(context, arm_prefix)}/controller_manager" if namespace_from_context(context, arm_prefix) else "/controller_manager"],
        )]
    )

    # 机器人控制器生成器
    controller_spawner_func = OpaqueFunction(
        function=controller_spawner,
        args=[robot_controller, arm_prefix]
    )

    # 夹爪控制器生成器
    gripper_controller_spawner = OpaqueFunction(
        function=lambda context: [Node(
            package="controller_manager",
            executable="spawner",
            namespace=namespace_from_context(context, arm_prefix),
            arguments=["left_gripper_controller",
                       "right_gripper_controller", "-c",
                       f"/{namespace_from_context(context, arm_prefix)}/controller_manager" if namespace_from_context(context, arm_prefix) else "/controller_manager"],
        )]
    )

    # 时序和序列控制
    LAUNCH_DELAY_SECONDS = 1.0 #启动延迟 秒

    # 延迟启动关节状态广播器
    delayed_joint_state_broadcaster = TimerAction(
        period=LAUNCH_DELAY_SECONDS,
        actions=[joint_state_broadcaster_spawner],
    )

    # 延迟启动机器人控制器
    delayed_robot_controller = TimerAction(
        period=LAUNCH_DELAY_SECONDS,
        actions=[controller_spawner_func],
    )
    
    # 延迟启动夹爪控制器
    delayed_gripper_controller = TimerAction(
        period=LAUNCH_DELAY_SECONDS,
        actions=[gripper_controller_spawner],
    )

     # 返回启动描述
    return LaunchDescription(
        declared_arguments + [
            robot_nodes_spawner_func,
            rviz_node,
        ] +
        [
            delayed_joint_state_broadcaster,
            delayed_robot_controller,
            delayed_gripper_controller,
        ]
    )
