#include <algorithm>
#include <chrono>
#include <cmath>
#include <memory>
#include <stdexcept>
#include <string>
#include <unordered_map>
#include <utility>
#include <vector>

#include <moveit/planning_scene/planning_scene.hpp>
#include <moveit/robot_model/robot_model.hpp>
#include <moveit/robot_state/robot_state.hpp>
#include <rclcpp/rclcpp.hpp>
#include <sensor_msgs/msg/joint_state.hpp>
#include <srdfdom/model.h>
#include <urdf_parser/urdf_parser.h>

// RViz joint-state filter:
//   slider GUI -> /joint_states_requested -> this node -> /joint_states -> RViz
// The GUI may request a colliding pose, but only the last accepted pose is
// published. This checks URDF collision geometry; it is not a physical safety system.
class CollisionGuard : public rclcpp::Node
{
public:
  CollisionGuard() : Node("collision_guard")
  {
    const auto description = declare_parameter<std::string>("robot_description", "");
    if (description.empty()) {
      throw std::runtime_error("robot_description is empty");
    }

    // URDF supplies links, joints, collision shapes, and joint limits.
    const auto urdf_model = urdf::parseURDF(description);
    if (!urdf_model) {
      throw std::runtime_error("Could not parse robot_description");
    }
    // MoveIt also expects an SRDF. We use an empty one because this small
    // viewer defines its allowed contact pairs directly below.
    auto srdf_model = std::make_shared<srdf::Model>();
    if (!srdf_model->initString(*urdf_model, "<robot name='portal'/>")) {
      throw std::runtime_error("Could not initialize semantic model");
    }

    // PlanningScene checks robot, portal-frame, floor, and roof collisions.
    model_ = std::make_shared<moveit::core::RobotModel>(urdf_model, srdf_model);
    scene_ = std::make_shared<planning_scene::PlanningScene>(model_);
    auto& allowed = scene_->getAllowedCollisionMatrixNonConst();

    // The Allowed Collision Matrix ignores contacts that are part of the
    // assembly. Other link pairs remain checked. Do not add a pair here just
    // to make a warning disappear without verifying the physical contact.
    // Adjacent links meet at their joints by design.
    for (const auto& item : urdf_model->joints_) {
      allowed.setEntry(item.second->parent_link_name, item.second->child_link_name, true);
    }
    // These parts are welded or supported by one another in the portal model.
    const std::vector<std::pair<std::string, std::string>> intentional_contacts = {
      { "post_front_left", "rail_left" },
      { "post_back_left", "rail_left" },
      { "post_front_right", "rail_right" },
      { "post_back_right", "rail_right" },
      { "rail_center", "rail_left" },
      { "rail_center", "rail_right" },
      { "ur20_mount", "rail_center" },
      // Same non-adjacent wrist pairs as the official UR MoveIt SRDF.
      { "ur20_wrist_1_link", "ur20_wrist_3_link" },
      { "ur20_tool0", "ur20_wrist_1_link" },
      { "ur20_tool0", "ur20_wrist_2_link" },
    };
    for (const auto& pair : intentional_contacts) {
      allowed.setEntry(pair.first, pair.second, true);
    }

    // state_ is the pose RViz actually sees; target_ is what the sliders ask for.
    variables_ = model_->getVariableNames();
    state_ = std::make_unique<moveit::core::RobotState>(model_);
    state_->setToDefaultValues();
    for (const auto& name : variables_) {
      const double initial = name == "ur20_shoulder_lift_joint" ? -M_PI / 2.0 : 0.0;
      state_->setVariablePosition(name, initial);
      target_[name] = initial;
    }
    // Refuse to start if the chosen home pose already intersects the model.
    state_->update();
    if (scene_->isStateColliding(*state_)) {
      collision_detection::CollisionResult::ContactMap contacts;
      scene_->getCollidingPairs(contacts, *state_);
      for (const auto& contact : contacts) {
        RCLCPP_ERROR(get_logger(), "Initial collision: %s / %s",
                     contact.first.first.c_str(), contact.first.second.c_str());
      }
      throw std::runtime_error("Initial robot pose is in collision");
    }

    // The launch file remaps the GUI output to /joint_states_requested.
    // robot_state_publisher subscribes only to our accepted /joint_states.
    publisher_ = create_publisher<sensor_msgs::msg::JointState>("/joint_states", 10);
    subscriber_ = create_subscription<sensor_msgs::msg::JointState>(
      "/joint_states_requested", 10,
      [this](const sensor_msgs::msg::JointState::SharedPtr message) { receive(message); });
    // At about 30 Hz, take small steps toward the requested pose.
    timer_ = create_wall_timer(std::chrono::milliseconds(33), [this]() { advance(); });
    RCLCPP_INFO(get_logger(), "Collision guard ready for %zu movable joints", variables_.size());
  }

private:
  void receive(const sensor_msgs::msg::JointState::SharedPtr& message)
  {
    // Ignore unknown joints and non-finite numbers. Clamp each requested
    // position to the joint's URDF range before checking for collisions.
    const auto count = std::min(message->name.size(), message->position.size());
    for (std::size_t i = 0; i < count; ++i) {
      auto target = target_.find(message->name[i]);
      if (target == target_.end() || !std::isfinite(message->position[i])) {
        continue;
      }
      double value = message->position[i];
      const auto& bounds = model_->getVariableBounds(message->name[i]);
      if (bounds.position_bounded_) {
        value = std::clamp(value, bounds.min_position_, bounds.max_position_);
      }
      if (std::abs(value - target->second) > 1e-7) {
        blocked_ = false;
      }
      target->second = value;
    }
  }

  void advance()
  {
    // Test a copy first: state_ is changed only after the copy passes.
    moveit::core::RobotState candidate(*state_);
    bool changed = false;
    for (const auto& name : variables_) {
      const double delta = target_.at(name) - state_->getVariablePosition(name);
      if (std::abs(delta) > 1e-7) {
        // 0.005 means metres for the two sliding joints and radians for the
        // UR20 joints. Small steps help detect collisions along a slider move.
        candidate.setVariablePosition(name, state_->getVariablePosition(name) +
                                            std::clamp(delta, -0.005, 0.005));
        changed = true;
      }
    }
    if (changed) {
      candidate.update();
      // A rejected step leaves RViz at the previous safe pose. This is a
      // sampled check, not a continuous swept-volume or trajectory planner.
      if (candidate.satisfiesBounds() && !scene_->isStateColliding(candidate)) {
        *state_ = candidate;
        blocked_ = false;
      } else {
        // Report the first colliding pair once, until the request changes.
        if (!blocked_) {
          collision_detection::CollisionResult::ContactMap contacts;
          scene_->getCollidingPairs(contacts, candidate);
          if (!contacts.empty()) {
            const auto& pair = contacts.begin()->first;
            RCLCPP_WARN(get_logger(), "Motion stopped: %s collides with %s",
                        pair.first.c_str(), pair.second.c_str());
          } else {
            RCLCPP_WARN(get_logger(), "Motion stopped at a joint limit");
          }
          blocked_ = true;
        }
      }
    }

    // Publish even while blocked so RViz and TF keep the accepted pose.
    sensor_msgs::msg::JointState output;
    output.header.stamp = now();
    output.name = variables_;
    output.position.reserve(variables_.size());
    for (const auto& name : variables_) {
      output.position.push_back(state_->getVariablePosition(name));
    }
    publisher_->publish(output);
  }

  moveit::core::RobotModelPtr model_;  // Parsed links, joints, and bounds.
  planning_scene::PlanningScenePtr scene_;
  std::unique_ptr<moveit::core::RobotState> state_;  // Last accepted pose.
  std::vector<std::string> variables_;
  std::unordered_map<std::string, double> target_;  // Requested slider pose.
  bool blocked_ = false;
  rclcpp::Publisher<sensor_msgs::msg::JointState>::SharedPtr publisher_;
  rclcpp::Subscription<sensor_msgs::msg::JointState>::SharedPtr subscriber_;
  rclcpp::TimerBase::SharedPtr timer_;
};

int main(int argc, char** argv)
{
  rclcpp::init(argc, argv);
  try {
    rclcpp::spin(std::make_shared<CollisionGuard>());
  } catch (const std::exception& error) {
    RCLCPP_FATAL(rclcpp::get_logger("collision_guard"), "%s", error.what());
    rclcpp::shutdown();
    return 1;
  }
  rclcpp::shutdown();
  return 0;
}
