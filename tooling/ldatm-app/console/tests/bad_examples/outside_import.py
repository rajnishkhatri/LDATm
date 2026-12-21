"""A bad example for AC-CN5.36 (ADR 0032): imports from outside the standard library and the viewer."""
import json

import requests
from yaml import safe_load

import author_forms
