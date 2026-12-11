"""Auditoría de actividad de los usuarios.

La plataforma ya audita la autenticación (`auth_eventos`). Este módulo audita
**lo que hace** cada usuario dentro de la aplicación: qué proceso abrió, qué
exportó, qué análisis pidió, qué respondió, qué administró.

El registro se alimenta de un middleware que compara el método y la plantilla
de la ruta con una lista curada de acciones. La lista es explícita a propósito:
registrar cada lectura llenaría la tabla de ruido y la haría inútil para
responder "¿qué hizo este usuario?".

Cada fila lleva el usuario, la acción, el IP, el dispositivo y un detalle en
JSON con lo relevante de la operación (el código de la licitación, el
identificador del documento, el proceso afectado).
"""
