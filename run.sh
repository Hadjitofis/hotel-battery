#!/bin/bash
set -e
python manage.py migrate
python load_data.py
python manage.py runserver
