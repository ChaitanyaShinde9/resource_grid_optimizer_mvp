#!/bin/bash
echo "Starting SmartGrid MVP..."
pip install django --break-system-packages -q
python manage.py runserver 0.0.0.0:8000
