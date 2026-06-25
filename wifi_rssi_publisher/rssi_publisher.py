#!/usr/bin/env python3
# rssi_publisher.py

import subprocess
import re
import rclpy
from rclpy.node import Node
from std_msgs.msg import Int32, String
from diagnostic_msgs.msg import DiagnosticStatus, KeyValue


class RSSIPublisher(Node):
    def __init__(self):
        super().__init__('rssi_publisher')

        # パラメータ
        self.declare_parameter('interface', 'wlan0')
        self.declare_parameter('publish_rate', 1.0)  # Hz

        self.interface = self.get_parameter('interface').get_parameter_value().string_value
        rate = self.get_parameter('publish_rate').get_parameter_value().double_value

        # Publisher
        self.pub_rssi = self.create_publisher(Int32, 'wifi/rssi', 10)
        self.pub_diag = self.create_publisher(DiagnosticStatus, 'wifi/diagnostics', 10)

        # Timer
        self.timer = self.create_timer(1.0 / rate, self.timer_callback)
        self.get_logger().info(f'RSSI publisher started on interface: {self.interface}')

    def get_rssi(self) -> int | None:
        try:
            result = subprocess.run(
                ['iw', 'dev', self.interface, 'link'],
                capture_output=True, text=True, timeout=2.0
            )
            match = re.search(r'signal:\s*([-\d]+)\s*dBm', result.stdout)
            if match:
                return int(match.group(1))
        except (subprocess.TimeoutExpired, FileNotFoundError) as e:
            self.get_logger().warn(f'Failed to get RSSI: {e}')
        return None

    def timer_callback(self):
        rssi = self.get_rssi()

        if rssi is None:
            self.get_logger().warn('RSSI unavailable', throttle_duration_sec=5.0)
            return

        # Int32 publish
        msg = Int32()
        msg.data = rssi
        self.pub_rssi.publish(msg)

        # Diagnostics publish
        diag = DiagnosticStatus()
        diag.name = f'WiFi RSSI ({self.interface})'
        diag.message = f'{rssi} dBm'
        diag.level = (DiagnosticStatus.OK if rssi > -70
                      else DiagnosticStatus.WARN if rssi > -85
                      else DiagnosticStatus.ERROR)
        diag.values = [KeyValue(key='rssi_dbm', value=str(rssi)),
                       KeyValue(key='interface', value=self.interface)]
        self.pub_diag.publish(diag)

        self.get_logger().debug(f'RSSI: {rssi} dBm')


def main(args=None):
    rclpy.init(args=args)
    node = RSSIPublisher()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == '__main__':
    main()