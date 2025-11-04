# Copyright 2025 Enactic, Inc.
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

import os
import xacro
from ament_index_python.packages import (
    get_package_share_directory,
)
from launch import LaunchDescription, LaunchContext
from launch.actions import (
    DeclareLaunchArgument,
    TimerAction,
    OpaqueFunction,
)
from launch.substitutions import (
    LaunchConfiguration,
    PathJoinSubstitution,
)
from launch_ros.actions import Node
from launch_ros.substitutions import FindPackageShare # 查找包的 share 目录
from moveit_configs_utils import MoveItConfigsBuilder # 用于构建 MoveIt 配置


# 生成机器人描述（URDF）的函数
def generate_robot_description(
    context: LaunchContext,
    description_package, # 机器人描述包名
    description_file,    # 机器人描述包名
    arm_type,            # 机械臂类型
    use_fake_hardware,   # 是否使用仿真硬件
    right_can_interface, # 右臂 CAN 接口，比如 can0
    left_can_interface,  # 左臂 CAN 接口，比如 can1
    arm_prefix,          # 机械臂命名前缀（可选，比如 left_/right_）
):
    """Render Xacro and return XML string."""
    # 获取参数的实际字符串值（从 LaunchConfiguration 中解析出来）
    description_package_str = context.perform_substitution(description_package)
    description_file_str = context.perform_substitution(description_file)
    arm_type_str = context.perform_substitution(arm_type)
    use_fake_hardware_str = context.perform_substitution(use_fake_hardware)
    right_can_interface_str = context.perform_substitution(right_can_interface)
    left_can_interface_str = context.perform_substitution(left_can_interface)
    arm_prefix_str = context.perform_substitution(arm_prefix)

    # 拼接 xacro 文件的完整路径
    xacro_path = os.path.join(
        get_package_share_directory(description_package_str),
        "urdf",
        "robot",
        description_file_str,
    )

    # 使用 xacro 解析该文件，并传入一系列参数，生成最终的 robot_description (URDF XML)
    robot_description = xacro.process_file(
        xacro_path,
        mappings={
            "arm_type": arm_type_str,                       # 机械臂类型，如 v10
            "bimanual": "true",                             # 表示这是一个双臂系统
            "use_fake_hardware": use_fake_hardware_str,     # 是否使用仿真硬件
            "ros2_control": "true",                         # 是否启用 ros2_control
            "left_can_interface": left_can_interface_str,   # 左臂 CAN 通信接口
            "right_can_interface": right_can_interface_str, # 右臂 CAN 通信接口
            # arm_prefix unused inside xacro but kept for completeness
        },
    ).toprettyxml(indent="  ")# 格式化输出的 XML，便于阅读

    return robot_description# 返回机器人描述的 XML 字符串

#生成机器人节点（状态发布、控制器管理器）
def robot_nodes_spawner(
    context: LaunchContext,
    description_package,
    description_file,
    arm_type,
    use_fake_hardware,
    controllers_file, # 控制器配置 YAML 文件
    right_can_interface,
    left_can_interface,
    arm_prefix,
):
    robot_description = generate_robot_description(
        context,
        description_package,
        description_file,
        arm_type,
        use_fake_hardware,
        right_can_interface,
        left_can_interface,
        arm_prefix,
    )

    # 获取控制器配置文件的路径（字符串形式）
    controllers_file_str = context.perform_substitution(controllers_file)
    # 构造 robot_description 的参数字典，供 ROS 2 节点使用
    robot_description_param = {"robot_description": robot_description}

    # 启动 robot_state_publisher 节点：发布机器人模型和 TF
    robot_state_pub_node = Node(
        package="robot_state_publisher",
        executable="robot_state_publisher",
        name="robot_state_publisher",
        output="screen",
        parameters=[robot_description_param],
    )

    # 启动 ros2_control_node：负责加载控制器管理器，连接硬件或仿真
    control_node = Node(
        package="controller_manager",
        executable="ros2_control_node",
        output="both",
        parameters=[robot_description_param, controllers_file_str],
    )

    return [robot_state_pub_node, control_node]


# 启动控制器 spawner（加载具体控制器，如轨迹控制、位置控制）
def controller_spawner(context: LaunchContext, robot_controller):
    robot_controller_str = context.perform_substitution(robot_controller)

    # 根据选择的控制器类型，决定左右臂的控制器名字
    if robot_controller_str == "forward_position_controller":
        left = "left_forward_position_controller"
        right = "right_forward_position_controller"
    elif robot_controller_str == "joint_trajectory_controller":
        left = "left_joint_trajectory_controller"
        right = "right_joint_trajectory_controller"
    else:
        raise ValueError(f"Unknown robot_controller: {robot_controller_str}")

    return [
        Node(
            package="controller_manager",
            executable="spawner",
            arguments=[left, right, "-c", "/controller_manager"],
        )
    ]

# 主函数：生成整个 launch 描述
def generate_launch_description():
    #声明所有可配置的 launch 参数
    declared_arguments = [
        DeclareLaunchArgument(
            "description_package",               # 机器人描述包
            default_value="openarm_description",
        ),
        DeclareLaunchArgument(
            "description_file",                  # xacro 文件名
            default_value="v11.urdf.xacro",
        ),
        DeclareLaunchArgument("arm_type", default_value="v10"), # 机械臂型号，如 v10
        DeclareLaunchArgument("use_fake_hardware", default_value="false"), # 是否使用仿真硬件
        DeclareLaunchArgument(
            "robot_controller",   # 选择加载哪种控制器
            default_value="joint_trajectory_controller", 
            choices=["forward_position_controller",
                     "joint_trajectory_controller"],
        ),
        DeclareLaunchArgument(   
            "runtime_config_package", default_value="openarm_bringup" # 运行时配置包（含控制器 yaml）
        ),
        DeclareLaunchArgument("arm_prefix", default_value=""),   # 机械臂前缀，比如 left_ / right_
        DeclareLaunchArgument("right_can_interface", default_value="can0"), # 右臂 CAN 接口
        DeclareLaunchArgument("left_can_interface", default_value="can1"),  # 左臂 CAN 接口
        DeclareLaunchArgument( 
            "controllers_file",   # 控制器配置 YAML 文件
            default_value="openarm_v10_bimanual_controllers.yaml",
        ),
    ]

    # 将参数封装为 LaunchConfiguration 对象，供后续使用
    description_package = LaunchConfiguration("description_package")
    description_file = LaunchConfiguration("description_file")
    arm_type = LaunchConfiguration("arm_type")
    use_fake_hardware = LaunchConfiguration("use_fake_hardware")
    robot_controller = LaunchConfiguration("robot_controller")
    runtime_config_package = LaunchConfiguration("runtime_config_package")
    controllers_file = LaunchConfiguration("controllers_file")
    right_can_interface = LaunchConfiguration("right_can_interface")
    left_can_interface = LaunchConfiguration("left_can_interface")
    arm_prefix = LaunchConfiguration("arm_prefix")

    # 拼接控制器配置文件的完整路径
    controllers_file = PathJoinSubstitution(
        [FindPackageShare(runtime_config_package), "config",
         "v10_controllers", controllers_file]
    )


    # 调用 robot_nodes_spawner（生成机器人状态和控制器管理节点）
    # 使用 OpaqueFunction 方式，动态生成节
    robot_nodes_spawner_func = OpaqueFunction(
        function=robot_nodes_spawner,
        args=[
            description_package,
            description_file,
            arm_type,
            use_fake_hardware,
            controllers_file,
            right_can_interface,
            left_can_interface,
            arm_prefix,
        ],
    )

    # 启动 joint_state_broadcaster（用于发布关节状态）
    # 使用 TimerAction 延迟 2 秒执行，确保 controller_manager 先启动
    jsb_spawner = Node(
        package="controller_manager",
        executable="spawner",
        arguments=["joint_state_broadcaster",
                   "--controller-manager", "/controller_manager"],
    )

    # 启动控制器（轨迹控制 / 位置控制）
    # 延迟 1 秒执行
    controller_spawner_func = OpaqueFunction(
        function=controller_spawner, args=[robot_controller])

    # 启动左右夹爪控制器
    # 延迟 1 秒执行
    gripper_spawner = Node(
        package="controller_manager",
        executable="spawner",
        arguments=["left_gripper_controller",
                   "right_gripper_controller", "-c", "/controller_manager"],
    )

    delayed_jsb = TimerAction(period=2.0, actions=[jsb_spawner])
    delayed_arm_ctrl = TimerAction(period=1.0, actions=[controller_spawner_func])
    delayed_gripper = TimerAction(period=1.0, actions=[gripper_spawner])

    #配置 MoveIt！
    moveit_config = MoveItConfigsBuilder(
        "openarm", package_name="openarm_bimanual_moveit_config" # 指定 MoveIt 配置包
    ).to_moveit_configs() # 构建 MoveIt 配置对象

    moveit_params = moveit_config.to_dict() # 转为字典，供 ROS 2 节点使用

     # 启动 MoveIt 的 move_group 节点，负责运动规划
    run_move_group_node = Node(
        package="moveit_ros_move_group",
        executable="move_group",
        output="screen",
        parameters=[moveit_params],
    )

    # 指定 RViz 配置文件路径，并启动 RViz 可视化
    rviz_cfg = os.path.join(
        get_package_share_directory(
            "openarm_bimanual_moveit_config"), "config", "moveit.rviz"
    )

    rviz_node = Node(
        package="rviz2",
        executable="rviz2",
        name="rviz2",
        output="log",
        arguments=["-d", rviz_cfg],
        parameters=[moveit_params], # 传入 MoveIt 参数，用于显示机器人模型等
    )

    # 回完整的 LaunchDescription，包含所有启动参数和节点
    return LaunchDescription( 
        declared_arguments  # 先添加所有 launch 参数声明
        + [
            robot_nodes_spawner_func, # 机器人节点（状态发布 + 控制器管理器）
            delayed_jsb,              # 延迟启动 joint_state_broadcaster
            delayed_arm_ctrl,         # 延迟启动控制器（轨迹/位置）
            delayed_gripper,          # 延迟启动夹爪控制器
            run_move_group_node,      # 启动 MoveIt 的运动规划节点
            rviz_node,                # 启动 RViz 可视化
        ]
    )


