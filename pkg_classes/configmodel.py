#!/usr/bin/python3
""" DIYHA Application Configuration Initializer """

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

import argparse
import logging
import logging.config


class ConfigModel:
    """ Command line argument model which expects an MQTT broker hostname or IP address,
        the location topic for the device and an option mode for the switch.
    """

    def __init__(self, logging_file):
        """ Parse the command line arguements """
        logging.config.fileConfig(fname=logging_file, disable_existing_loggers=False)
        # Get the logger specified in the file
        self.logger = logging.getLogger(__name__)
        parser = argparse.ArgumentParser('Command Line Parser')
        parser.add_argument('--m', help='MQTT server name or IP address')
        parser.add_argument('--l', help='Location topic required')
        parser.add_argument('--w', help='Web server name or IP required')
        parser.add_argument('--d', help='Display type or NA')
        parser.add_argument('--a', help='Application identifier or NA')
        args = parser.parse_args()
        # command line arguement for the MQTT broker hostname or IP
        if args.m is None:
            self.logger.error("Terminating --MQTT not provided")
            exit()  # mandatory
        self.broker_ip = args.m
        # command line argument for the location topic
        if args.l is None:
            self.logger.error("Terminating --location topic not provided")
            exit()  # mandatory
        self.location = args.l
        # command line argument for the webserver topic
        if args.w is None:
            self.logger.error("Terminating --webserver not provided")
            exit()  # mandatory
        self.webserver = args.w
        server = self.webserver.split(".", 1)
        self.server_name = server[0]
        if args.d is None:
            self.logger.error("Terminating --Display not provided")
            exit()  # mandatory
        self.display_name = args.d
        if args.a is None:
            self.logger.error("Terminating --Application not provided")
            exit()  # mandatory
        self.app_identifier = args.a

    def get_broker(self, ):
        """ MQTT BORKER hostname or IP address."""
        return self.broker_ip

    def get_location(self, ):
        """ MQTT location topic for the device. """
        return self.location

    def get_server_name(self, ):
        """ Web server hostname or IP address """
        return self.server_name

    def get_django_api_url(self, ):
        """ Web server hostname or IP address """
        return 'http://' + self.webserver + "/api"

    def get_display_name(self, ):
        """ Does device have OLED display """
        return self.display_name

    def get_application_name(self, ):
        """ Does device have OLED display """
        return self.app_identifier

    def get_temperature_topic(self, ):
        """ temperature """
        return self.get_location() + "/temperature"

    def get_humidity_topic(self, ):
        """ humidity """
        return self.get_location() + "/humidity"

    def get_gas_topic(self, ):
        """ gas """
        return self.get_location() + "/gas"

    def get_lux_topic(self, ):
        """ lux """
        return self.get_location() + "/lux"
