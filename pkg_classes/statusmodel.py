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
import digitalio
import board
from PIL import Image, ImageDraw, ImageFont
from adafruit_rgb_display import st7789
import busio
import adafruit_ssd1306

class StatusModel:
    """ Collect CPU and OS metrics. Publish and log the information every 15 minutes. """

    def __init__(self, client, django, oled):
        ''' Setup MQTT topics and initialize data elements '''
        self.client = client
        self.django = django
        self.host = socket.gethostname()
        self.cpu_topic = "diy/" + self.host + "/cpu"
        self.celsius_topic = "diy/" + self.host + "/cpucelsius"
        self.disk_topic = "diy/" + self.host + "/disk"
        self.os_version_topic = "diy/" + self.host + "/os"
        self.pi_version_topic = "diy/" + self.host + "/pi"
        self.ip_address_topic = "diy/" + self.host + "/ip"
        self.cpu_accumulator = 0.0
        self.celsius_accumulator = 0.0
        self.disk_free_accumulator = 0.0
        self.iterations = 0.0
        self.who_state = True
        self.oled_display = oled
        self.oled_row = 3 # start on row zero after increment. Roll display messages
        if self.oled_display == "st7789":
            self.init_st7789_display()
        elif self.oled_display == "sd1306":
            self.init_sd1306_display()

    def init_st7789_display(self, ):
        # Configuration for CS and DC pins (these are FeatherWing defaults on M0/M4):
        cs_pin = digitalio.DigitalInOut(board.CE0)
        dc_pin = digitalio.DigitalInOut(board.D25)
        reset_pin = None

        # Config for display baudrate (default max is 24mhz):
        BAUDRATE = 64000000

        # Setup SPI bus using hardware SPI:
        spi = board.SPI()

        # Create the ST7789 display:
        self.disp = st7789.ST7789(
            spi,
            cs=cs_pin,
            dc=dc_pin,
            rst=reset_pin,
            baudrate=BAUDRATE,
            width=135,
            height=240,
            x_offset=53,
            y_offset=40,
        )

        # Create blank image for drawing.
        # Make sure to create image with mode 'RGB' for full color.
        self.height = self.disp.width  # we swap height/width to rotate it to landscape!
        self.width = self.disp.height
        self.image = Image.new("RGB", (self.width, self.height))
        self.rotation = 270

        # Get drawing object to draw on image.
        self.draw = ImageDraw.Draw(self.image)

        # Draw a black filled box to clear the image.
        self.draw.rectangle((0, 0, self.width, self.height), outline=0, fill=(0, 0, 0))
        self.disp.image(self.image, self.rotation)
        # Draw some shapes.
        # First define some constants to allow easy resizing of shapes.
        padding = -2
        top = padding
        bottom = self.height - padding
        # Move left to right keeping track of the current x position for drawing shapes.
        x = 0

        # Alternatively load a TTF font.  Make sure the .ttf font file is in the
        # same directory as the python script!
        # Some other nice fonts to try: http://www.dafont.com/bitmap.php
        self.font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 24)

        # Turn on the backlight
        backlight = digitalio.DigitalInOut(board.D22)
        backlight.switch_to_output()
        backlight.value = True

    def init_sd1306_display(self,):
        # Create the I2C interface.
        i2c1 = busio.I2C(board.SCL, board.SDA)
        self.disp = adafruit_ssd1306.SSD1306_I2C(128, 32, i2c1)

        # Clear display.
        self.disp.fill(0)
        self.disp.show()

        self.image = Image.new("1", (self.disp.width, self.disp.height))
        self.draw = ImageDraw.Draw(self.image)
        self.draw.rectangle((0, 0, self.disp.width, self.disp.height), outline=0, fill=0)
        self.font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 14)

    def get_server_name(self, ):
        ''' return local host name'''
        return self.host

    def collect_data(self, ):
        ''' collect one sample of data '''
        self.cpu_accumulator += psutil.cpu_percent(interval=1)
        cpu = CPUTemperature()
        self.celsius_accumulator += cpu.temperature
        disk = psutil.disk_usage('/')
        # Divide from Bytes -> KB -> MB -> GB
        self.disk_free_accumulator += round(disk.free / 1024.0 / 1024.0 / 1024.0, 1)
        self.iterations += 1.0

    def publish_averages(self, ):
        ''' publish cpu temperature and free disk to MQTT '''
        dict = {"name": self.host}
        if self.iterations > 0:
            cpu = self.cpu_accumulator / self.iterations
            celsius = self.celsius_accumulator / self.iterations
            free = self.disk_free_accumulator / self.iterations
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
            self.iterations = 0.0

    def publish_os_version(self, ):
        ''' get the current os version and make available to observers '''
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
        cmd = subprocess.Popen('cat /proc/device-tree/model', shell=True, stdout=subprocess.PIPE)
        for line in cmd.stdout:
            key, value = line.split(b' Pi ')
            data, chaff = value.split(b'\x00')
            self.piVersion = str(data, 'utf-8')
            self.client.publish(self.pi_version_topic, self.piVersion, 0, True)
            # self.logger.info( piVersion )

    def publish_ip_address(self, ):
        ''' get the current ip address and make available to observers '''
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

    def start(self):
        """ Start the monitoring thread """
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
            sleep(30)
            self.collect_data()
            if self.iterations >= 2.0:

                celsius = self.celsius_accumulator / self.iterations
                cpu = self.cpu_accumulator / self.iterations

                self.publish_averages()

                if self.who_state and self.oled_display == "st7789":
                    self.draw.rectangle((0, 0, self.width, self.height), outline=0, fill=(0, 0, 0))
                    self.disp.image(self.image, self.rotation)
                    self.oled_row += 1
                    if self.oled_row > 3:
                        self.oled_row = 0
                    self.draw.text((0, self.oled_row * 30), self.host, font=self.font, fill="#FFFF00")
                    self.oled_row += 1
                    if self.oled_row > 3:
                        self.oled_row = 0
                    self.draw.text((0, self.oled_row * 30), self.ip_address, font=self.font, fill="#FFFFFF")
                    info = "CPU: {0:.1f}%  ".format(cpu) + "{0:.1f}C".format(celsius)
                    self.oled_row += 1
                    if self.oled_row > 3:
                        self.oled_row = 0
                    self.draw.text((0, self.oled_row * 30), info, font=self.font, fill="#FFFFFF")
                    info = self.piVersion
                    self.oled_row += 1
                    if self.oled_row > 3:
                        self.oled_row = 0
                    self.draw.text((0, self.oled_row * 30), info, font=self.font, fill="#FFFFFF")
                    self.disp.image(self.image, self.rotation)
                    self.oled_row += 1
                    if self.oled_row > 3:
                        self.oled_row = 0

                elif self.who_state and self.oled_display == "sd1306":
                    self.draw.rectangle((0, 0, self.disp.width, self.disp.height), outline=0, fill=0)
                    self.draw.text((0, -1), self.host, font=self.font, fill=255)
                    self.draw.text((0, 16), self.ip_address, font=self.font, fill=255)
                    self.disp.image(self.image)
                    self.disp.show()

    def set_who_status(self, state):
        self.who_state = state


    def stop(self, ):
        """ Turn power off to the GPIO pin. """
        self.inactive = True
