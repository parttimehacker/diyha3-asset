#!/usr/bin/python3
""" DIYHA MQTT CPU and OS monitor """

# The MIT License (MIT)
#
# Copyright (c) 2019 parttimehacker@gmail.com
#
# Permission is hereby granted, free of charge, to any person obtaining a copy
# of this software and associated documentation files (the "Software"), to deal
# in the Software without restriction, including without limitation the rights
# to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
# copies of the Software, and to permit persons to whom the Software is
# furnished to do so, subject to the following conditions:
#
# The above copyright notice and this permission notice shall be included in
# all copies or substantial portions of the Software.
#
# THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
# IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
# FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
# AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
# LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
# OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN
# THE SOFTWARE.

import socket
import subprocess
from threading import Thread
from time import sleep
import psutil
from gpiozero import CPUTemperature
import logging
import logging.config
import RPi.GPIO as GPIO
from pkg_classes.st7789hal import ST7789HAL
from pkg_classes.ssd1306hal import SSD1306HAL


class StatusModel:
    """ Collect CPU and OS metrics. Publish and log the information every 15 minutes. """

    def __init__(self, logging_file, django, display):
        ''' Setup MQTT topics and initialize data elements '''
        logging.config.fileConfig(fname=logging_file, disable_existing_loggers=False)
        # Get the logger specified in the file
        self.logger = logging.getLogger(__name__)
        self.client = None
        self.waiting_for_client = True
        self.django = django
        self.host = socket.gethostname()
        self.cpu_topic = "diy/" + self.host + "/cpu"
        self.celsius_topic = "diy/" + self.host + "/cpucelsius"
        self.disk_topic = "diy/" + self.host + "/disk"
        self.os_version_topic = "diy/" + self.host + "/os"
        self.pi_version_topic = "diy/" + self.host + "/pi"
        self.ip_address_topic = "diy/" + self.host + "/ip"
        self.host_app_topic = "diy/" + self.host + "/app"
        self.cpu_accumulator = 0.0
        self.celsius_accumulator = 0.0
        self.disk_free_accumulator = 0.0
        self.computations = 0.0
        self.display_mode = 0
        self.display_name = display
        self.display_server_info = True
        if self.display_name == "st7789":
            self.disp = ST7789HAL(logging_file)
            self.app_data = ["", "", "", ""]
            self.button_a_topic = "diy/" + self.host + "/buttona"
            self.button_a_interrupts = 0
            self.button_a_interrupt_toggle = "OFF"
            self.who_state = "OFF"
            self.button_b_topic = "diy/" + self.host + "/buttonb"
            self.button_b_interrupts = 0
            self.button_b_interrupt_toggle = "OFF"
        elif self.display_name == "sd1306":
            self.disp = SSD1306HAL(logging_file)
            self.app_data = ["", "", "", ""]
        else:
            self.disp = "No Display"

    def set_client(self, client):
        """ Define the client and prepare for publishing
        """
        self.logger.info("Client initialized")
        self.client = client
        self.waiting_for_client = False
        self.logger.info("Class ready")

    def get_server_name(self, ):
        ''' return local host name'''
        return self.host

    def get_host_app_topic(self, ):
        ''' return local host app topic '''
        return self.host_app_topic

    def set_application_text(self, text="Application Name", row=0):
        self.disp.display_text(text, row)

    def collect_data(self, ):
        ''' collect one sample of data '''
        self.cpu_accumulator += psutil.cpu_percent(interval=1)
        cpu = CPUTemperature()
        self.celsius_accumulator += cpu.temperature
        disk = psutil.disk_usage('/')
        # Divide from Bytes -> KB -> MB -> GB
        self.disk_free_accumulator += round(disk.free / 1024.0 / 1024.0 / 1024.0, 1)
        self.computations += 1.0

    def publish_averages(self, ):
        ''' publish cpu temperature and free disk to MQTT '''
        if self.waiting_for_client:
            self.logger.error("Client not initialized")
            return
        dict = {"name": self.host}
        if self.computations > 0:
            cpu = self.cpu_accumulator / self.computations
            celsius = self.celsius_accumulator / self.computations
            free = self.disk_free_accumulator / self.computations
            info = "{0:.1f}".format(cpu)
            self.client.publish(self.cpu_topic, str(info), 0, True)
            dict["cpu_usage"] = info
            # self.logger.info( "CPU: " + str( info ) )
            info = "{0:.1f}".format(celsius)
            self.client.publish(self.celsius_topic, str(info), 0, True)
            dict["celsius_measure"] = info
            # self.logger.info( "Celsius: " + str( info ) )
            info = "{0:.1f}".format(free)
            self.client.publish(self.disk_topic, str(info), 0, True)
            dict["disk_space"] = info
            self.django.put_server_status(dict)
            # self.logger.info( "Disk: " + str( info ) )
            self.cpu_accumulator = 0.0
            self.celsius_accumulator = 0.0
            self.disk_free_accumulator = 0.0
            self.computations = 0.0

    def publish_os_version(self, ):
        ''' get the current os version and make available to observers '''
        if self.waiting_for_client:
            self.logger.error("Client not initialized")
            return
        cmd = subprocess.Popen('cat /etc/os-release', shell=True, stdout=subprocess.PIPE)
        for line in cmd.stdout:
            if b'=' in line:
                key, value = line.split(b'=')
                if b'VERSION' == key:
                    data, chaff = value.split(b'\n')
                    strData = str(data, 'utf-8')
                    self.osVersion = "Raspbian " + strData.replace('"', '')
                    self.client.publish(self.os_version_topic, self.osVersion, 0, True)
                    # self.logger.info( osVersion )

    def publish_pi_version(self, ):
        ''' get the current pi version and make available to observers '''
        if self.waiting_for_client:
            self.logger.error("Client not initialized")
            return
        cmd = subprocess.Popen('cat /proc/device-tree/model', shell=True, stdout=subprocess.PIPE)
        for line in cmd.stdout:
            key, value = line.split(b' Pi ')
            data, chaff = value.split(b'\x00')
            self.piVersion = str(data, 'utf-8')
            self.client.publish(self.pi_version_topic, self.piVersion, 0, True)
            # self.logger.info( piVersion )

    def publish_ip_address(self, ):
        ''' get the current ip address and make available to observers '''
        if self.waiting_for_client:
            self.logger.error("Client not initialized")
            return
        self.host = socket.gethostname()
        ip = subprocess.check_output(["hostname", "-I"])
        # print(ip)
        ips = ip.decode("utf-8")
        # print(ips)
        ipss = ips.split(" ", 1)
        self.ip_address = ipss[0]
        # print(self.ip_address)
        self.client.publish(self.ip_address_topic, self.ip_address, 0, True)
        # self.logger.info( self.host )
        # self.logger.info( self.ip_address )

    # Interrupt handler function
    def button_a_interrupt(self, channel):
        # print("Button pressed - A")
        # print(channel)
        self.button_a_interrupts += 1

    def button_b_interrupt(self, channel):
        # self.toggle_who_status()
        print("Button pressed - B")
        print(channel)
        self.button_b_interrupts += 1

    def start(self):
        """ Start the monitoring thread """
        if self.display_name == "st7789":
            # Set up GPIO pin for interrupt
            BUTTON_A_PIN = 23
            GPIO.setmode(GPIO.BCM)
            GPIO.setup(BUTTON_A_PIN, GPIO.IN, pull_up_down=GPIO.PUD_UP)
            GPIO.add_event_detect(BUTTON_A_PIN, GPIO.FALLING, callback=self.button_a_interrupt, bouncetime=300)
            BUTTON_B_PIN = 24
            GPIO.setup(BUTTON_B_PIN, GPIO.IN, pull_up_down=GPIO.PUD_UP)
            # Add interrupt event detection
            GPIO.add_event_detect(BUTTON_B_PIN, GPIO.FALLING, callback=self.button_b_interrupt, bouncetime=300)
        self.publish_os_version()
        self.publish_pi_version()
        self.publish_ip_address()
        self.inactive = False
        dict = {"name": self.host}
        dict["ip_address"] = self.ip_address
        dict["os_version"] = self.osVersion
        dict["pi_version"] = self.piVersion
        self.django.put_server_asset(dict)
        # start the timed data collection
        led_thread = Thread(target=self.collect_metrics, args=())
        led_thread.daemon = True
        led_thread.start()


    def collect_metrics(self):
        """ sleep and then collect data, averaging every 15 minutes """
        while True:

            if self.inactive:
                return

            #  give sensors time to take measurements that are unique to each device
            sleep(10)
            self.collect_data()

            # compute for display celsius and cpu utilization
            celsius = self.celsius_accumulator / self.computations
            cpu = self.cpu_accumulator / self.computations

            # average collected CPU data
            if self.computations >= 6:
                self.publish_averages()

            if self.display_name == "st7789":
                if self.button_a_interrupts > 0:
                    self.button_a_interrupts = 0
                    self.toggle_who_status()
                    if self.button_a_interrupt_toggle == "ON":
                        self.button_a_interrupt_toggle = "OFF"
                    else:
                        self.button_a_interrupt_toggle = "ON"
                    self.client.publish(self.button_a_topic, self.button_a_interrupt_toggle, 0, True)
                    self.client.publish("diy/system/who", self.who_state, 0, True)

                if self.button_b_interrupts > 0:
                    self.button_b_interrupts = 0
                    if self.button_b_interrupt_toggle == "ON":
                        self.button_b_interrupt_toggle = "OFF"
                    else:
                        self.button_b_interrupt_toggle = "ON"
                    self.client.publish(self.button_b_topic, self.button_b_interrupt_toggle, 0, True)

            # if the server does not have an OLED display then all done
            if self.display_name == "No Display":
                return

            #  display server and CPU status information
            if self.display_mode == 0:
                if self.display_name == "st7789":
                    self.disp.display_text(0, self.host, fill="#FFFF00")
                    self.disp.display_text(1, self.ip_address)
                    info = "CPU: {0:.1f}%  ".format(cpu) + "{0:.1f}C".format(celsius)
                    self.disp.display_text(2, info)
                    self.disp.display_text(3, self.piVersion)
                else:
                    self.disp.display_text(0, self.host)
                    self.disp.display_text(1, self.ip_address)
                self.disp.update_display()
                self.display_mode = 1

            # display application specific information passed by MQTT topics
            elif self.display_mode == 1:
                if self.display_name == "st7789":
                    self.disp.display_text(0, self.app_data[0], fill="#00FF00")
                    self.disp.display_text(1, self.app_data[1])
                    self.disp.display_text(2, self.app_data[2])
                    self.disp.display_text(3, self.app_data[3])
                else:
                    self.disp.display_text(0, self.app_data[0], fill="00FF00")
                    self.disp.display_text(1, self.app_data[1])
                self.disp.update_display()
                self.display_mode = 2

            else:
                self.disp.clear_display()
                self.display_mode = 0

    def set_app_data(self, text="", row=0):
        print(text,row)
        if self.display_name == "st7789":
            if row >= 0 and row <= 3:
                self.app_data[row] = text
        elif self.display_name == "sd1306":
            if row >= 0 and row <= 1:
                self.app_data[row] = text

    def set_who_status(self, state):
        print("set_who_state: enter")
        print("---state =", state)
        print("---who_state =", self.who_state)
        self.who_state = state
        print("set_who_state: exit")
        print("---who_state =", self.who_state)

    def toggle_who_status(self, ):
        print("toggle_who_state: enter")
        print("---who_state =", self.who_state)
        if self.who_state == "OFF":
            self.who_state = "ON"
        else:
            self.who_state = "OFF"
        print("toggle_who_state: exit")
        print("---who_state =", self.who_state)

    def stop(self, ):
        """ Turn power off to the GPIO pin. """
        self.inactive = True
