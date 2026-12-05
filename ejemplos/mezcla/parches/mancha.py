"""Parche de ejemplo: corrige sólo una zona en unos cuadros (como la mano de Paul en Uncle Albert v04)."""
import cv2


def parche(f, imagen, ctx):
    cv2.circle(imagen, (270, 480), 60, (0, 200, 255), -1, cv2.LINE_AA)
    cv2.putText(imagen, f"parche {f}", (170, 600), 0, .9, (255, 255, 255), 2, cv2.LINE_AA)
    return imagen
