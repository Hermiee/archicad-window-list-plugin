# 🚗 Rampen Generator - Blender Addon

Blender-Plugin zur automatischen Generierung von Tiefgaragen-Rampen mit Ausrundungen.

## Features

- **4-Punkt-Methode**: 4 Vertices im Edit Mode auswählen → Rampe generieren
- **Koordinaten-Eingabe**: XYZ-Koordinaten manuell eingeben
- **Vertikale Ausrundungen**: Kreisbögen oben (Straße) und unten (TG)
- **Richtlinien-Check**: Warnung bei Überschreitung von Gefälle, Breite, Querneigung
- **Konfigurierbar**: Radien, Mesh-Auflösung, Plattenstärke
- **Deutsche UI**: Optimiert für österreichische/deutsche Architekten

## Installation

1. Diesen Ordner als `.zip` herunterladen
2. Blender → Edit → Preferences → Add-ons → Install
3. ZIP-Datei auswählen
4. "Mesh: Rampen Generator" aktivieren
5. Panel: 3D Viewport → Sidebar (N) → Tab "Rampe"

## Anleitung

### Methode 1: Vertex-Selektion
1. Ein Mesh mit mindestens 4 Vertices erstellen (oder importiertes ArchiCAD-Modell)
2. In den Edit Mode wechseln
3. Genau 4 Eckpunkte der Rampe auswählen
4. Im Panel "Rampe aus 4 Vertices" klicken
5. Rampe wird automatisch generiert

### Methode 2: Koordinaten
1. Im Panel "Rampe aus Koordinaten" klicken
2. 4 XYZ-Koordinaten eingeben
3. OK drücken → Rampe wird generiert

## Parameter

| Parameter | Standard | Beschreibung |
|-----------|----------|--------------|
| Radius oben | 20m | Ausrundung Straßenseite |
| Radius unten | 15m | Ausrundung TG-Seite |
| Längs-Segmente | 40 | Mesh-Auflösung längs |
| Quer-Segmente | 8 | Mesh-Auflösung quer |
| Plattenstärke | 0.20m | Dicke der Rampenplatte |
| Max Gefälle | 15% | Richtlinien-Grenzwert |

## Richtlinien

- Max Längsgefälle: 15% (Wohnen), 10% (Gewerbe)
- Min Ausrundungsradius oben: 20m
- Min Ausrundungsradius unten: 15m
- Min Breite: 2.75m (einspurig), 5.50m (zweispurig)
- Max Querneigung: 2.5%

## Kompatibilität

- Blender 3.0+
- Python 3.10+
- NumPy (in Blender enthalten)

## Lizenz

MIT License
