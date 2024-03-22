#!/usr/bin/python3
""" DIYHA asset
    Send server information to MQTT broker
"""

# The MIT License (MIT)
#
# Copyright (c) 2021 parttimehacker@gmail.com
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

import logging.config
import time
import paho.mqtt.client as mqtt
import os
import math

import pkg_classes.diyhamodel
from pkg_classes.testmodel import TestModel
from pkg_classes.topicmodel import TopicModel
from pkg_classes.whoview import WhoView
from pkg_classes.configmodel import ConfigModel
from pkg_classes.statusmodel import StatusModel
from pkg_classes.djangomodel import DjangoModel
from pkg_classes.diyhamodel import DiyhaModel

# Start logging and enable imported classes to log appropriately.

LOGGING_FILE = '/usr/local/asset/logging.ini'
logging.config.fileConfig(fname=LOGGING_FILE, disable_existing_loggers=False)
LOGGER = logging.getLogger(__name__)
LOGGER.info('Application started')

# get the command line arguements

CONFIG = ConfigModel(LOGGING_FILE)

DIYHA = DiyhaModel(LOGGING_FILE)
app_name = os.path.basename(__file__)
DIYHA.add_application(app_name)

# setup web server updates

DJANGO = DjangoModel(LOGGING_FILE)
DJANGO.set_django_urls(CONFIG.get_django_api_url())

STATUS = StatusModel(LOGGING_FILE, DJANGO, CONFIG.get_display_name())

# Location is used to create the switch topics

TOPIC = TopicModel()  # Location MQTT topic
TOPIC.set(CONFIG.get_location())

# Set up who message handler from MQTT broker and wait for client.

WHO = WhoView(LOGGING_FILE, DJANGO)

# process diy/system/test development messages

TEST = TestModel(LOGGING_FILE)


# Process MQTT messages using a dispatch table algorithm.

def system_message(client, msg):
    """ Log and process system messages. """
    # pylint: disable=unused-argument
    LOGGER.info(msg.topic + " " + msg.payload.decode('utf-8'))
    if msg.topic == 'diy/system/test':
        TEST.on_message(msg.payload)
    elif msg.topic == 'diy/system/who':
        if msg.payload == b'ON':
            WHO.turn_on()
           # STATUS.set_who_status("ON")
        else:
            WHO.turn_off()
            # STATUS.set_who_status("OFF")


#  A dictionary dispatch table is used to parse and execute MQTT messages.

TOPIC_DISPATCH_DICTIONARY = {
    "diy/system/test":
        {"method": system_message},
    "diy/system/who":
        {"method": system_message}
}


def on_message(client, userdata, msg):
    """ dispatch to the appropriate MQTT topic handler """
    # pylint: disable=unused-argument
    # print(msg.topic)
    if CONFIG.get_display_name() != "NA":
        rows = 0
        if CONFIG.get_display_name() == "st7789":
            rows = 2
        if CONFIG.get_application_name() == pkg_classes.diyhamodel.SENSOR_ID:
            if msg.topic == CONFIG.get_temperature_topic():
                DIYHA.temperature = float(str(msg.payload, encoding='utf-8'))
                text_msg = f"T: {DIYHA.temperature}F H: {DIYHA.humidity}%"
                STATUS.set_app_data(text=text_msg, row=rows)
            elif msg.topic == CONFIG.get_humidity_topic():
                DIYHA.humidity = float(str(msg.payload, encoding='utf-8'))
                # text_msg = str('T: {:2.1}F H: {:2.1%}'.format(DIYHA.temperature, DIYHA.humidity))
                # sprintf("T: %.1fF H: %.1f",DIYHA.temperature,DIYHA.humidity)
                text_msg = f"T: {DIYHA.temperature}F H: {DIYHA.humidity}%"
                STATUS.set_app_data(text=text_msg, row=rows)
            elif msg.topic == CONFIG.get_gas_topic():
                DIYHA.gas = float(str(msg.payload, encoding='utf-8'))
                if CONFIG.get_display_name() == "st7789":
                    text_msg = f"G: {DIYHA.gas}o L: {DIYHA.lux}x"
                    STATUS.set_app_data(text=text_msg, row=rows + 1)
            elif msg.topic == CONFIG.get_lux_topic():
                DIYHA.lux = float(str(msg.payload, encoding='utf-8'))
                if CONFIG.get_display_name() == "st7789":
                    text_msg = f"G: {DIYHA.gas}o L: {DIYHA.lux}x"
                    STATUS.set_app_data(text=text_msg, row=rows + 1)
            else:
                TOPIC_DISPATCH_DICTIONARY[msg.topic]["method"](client, msg)
    else:
        TOPIC_DISPATCH_DICTIONARY[msg.topic]["method"](client, msg)


def on_connect(client, userdata, flags, rc_msg):
    """ Subscribing in on_connect() means that if we lose the connection and
        reconnect then subscriptions will be renewed.
    """
    # pylint: disable=unused-argument
    client.subscribe("diy/system/test", 1)
    client.subscribe("diy/system/who", 1)


def on_disconnect(client, userdata, rc_msg):
    """ Subscribing on_disconnect() tilt """
    # pylint: disable=unused-argument
    client.connected_flag = False
    client.disconnect_flag = True


if __name__ == '__main__':

    # Setup MQTT handlers then wait for timed events or messages

    CLIENT = mqtt.Client()
    CLIENT.on_connect = on_connect
    CLIENT.on_disconnect = on_disconnect
    CLIENT.on_message = on_message

    # initilze the Who client for publishing.

    WHO.set_client(CLIENT)

    # command line argument for the switch mode - motion activated is the default

    CLIENT.connect(CONFIG.get_broker(), 1883, 60)
    CLIENT.loop_start()

    time.sleep(2)  # let MQTT stuff initialize

    # initialize status monitoring

    WHO.set_client(CLIENT)

    CLIENT.subscribe(STATUS.get_host_app_topic(), 1)

    time.sleep(2.0)

    STATUS.set_client(CLIENT)

    if CONFIG.get_display_name() != "NA":
        if CONFIG.get_application_name() == pkg_classes.diyhamodel.SENSOR_ID:
            # subscribe to environment data
            CLIENT.subscribe(CONFIG.get_temperature_topic(), 1)
            CLIENT.subscribe(CONFIG.get_humidity_topic(), 1)
            CLIENT.subscribe(CONFIG.get_gas_topic(), 1)
            CLIENT.subscribe(CONFIG.get_lux_topic(), 1)
            if CONFIG.get_display_name() == "st7789":
                STATUS.set_app_data(text="ENVIRONMENT", row=0)
                STATUS.set_app_data(text="BME680 / VEML7700", row=1)
                STATUS.set_app_data(text="T: 77.7F   H: 77.7%", row=2)
                STATUS.set_app_data(text="G: 7777.7o L: 777.7lx", row=3)
            else:
                STATUS.set_app_data(text="T: 77.7F   H: 77.7%", row=0)
                STATUS.set_app_data(text="G: 7777.7o L: 777.7lx", row=1)

    STATUS.start()

    # Loop forever waiting for motion

    while True:
        time.sleep(2.0)
