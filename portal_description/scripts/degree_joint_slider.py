#!/usr/bin/env python3
"""Joint sliders with degrees for rotations and metres for translations.

ROS JointState messages still use radians and metres. This changes only what
the human sees next to each slider.
"""

from math import degrees
import signal
import sys
import threading
import xml.etree.ElementTree as ET

from joint_state_publisher.joint_state_publisher import JointStatePublisher
from joint_state_publisher_gui.joint_state_publisher_gui import JointStatePublisherGui
from python_qt_binding.QtWidgets import QApplication
import rclpy


def display_value(name, value, angular_joints):
    if name in angular_joints:
        return f'{degrees(value):.1f}°'
    return f'{value:.3f} m'


class TypedJointStatePublisher(JointStatePublisher):
    def __init__(self):
        self.angular_joints = set()
        super().__init__(None)

    def configure_robot(self, description):
        # Keep the joint type because the standard GUI stores only its limits.
        root = ET.fromstring(description)
        self.angular_joints = {
            joint.get('name') for joint in root.findall('joint')
            if joint.get('type') in ('revolute', 'continuous')
        }
        super().configure_robot(description)


class DegreeJointSlider(JointStatePublisherGui):
    def initializeSliders(self):
        super().initializeSliders()
        for widget in self.sliders:
            name = widget.label.text()
            unit = 'deg' if name in self.jsp.angular_joints else 'm'
            widget.label.setText(f'{name} ({unit})')
            widget.display.setFixedWidth(85)
            self.show_value(name)

    def show_value(self, name):
        info = self.joint_map[name]
        info['display'].setText(
            display_value(name, info['joint']['position'], self.jsp.angular_joints)
        )

    def onSliderValueChangedOne(self, name):
        info = self.joint_map[name]
        joint = info['joint']
        joint['position'] = self.sliderToValue(info['slider'].value(), joint)
        self.show_value(name)

    def updateSliders(self):
        super().updateSliders()
        for name in self.joint_map:
            self.show_value(name)


def main():
    rclpy.init()
    app = QApplication(sys.argv)
    publisher = TypedJointStatePublisher()
    window = DegreeJointSlider('Portal joint sliders', publisher)
    window.show()

    spin_thread = threading.Thread(target=window.loop, daemon=True)
    spin_thread.start()
    signal.signal(signal.SIGINT, signal.SIG_DFL)
    result = app.exec() if hasattr(app, 'exec') else app.exec_()
    spin_thread.join(timeout=1)
    publisher.destroy_node()
    rclpy.shutdown()
    return result


if __name__ == '__main__':
    sys.exit(main())
