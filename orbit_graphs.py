"""Графическое представление параметров движения в реальном времени."""
import tkinter as tk


class OrbitGraphs:
    def __init__(self, period):
        self.window = tk.Tk()
        self.window.title("NEAR Shoemaker на орбите Эроса — графики модели")
        self.canvas = tk.Canvas(self.window, width=680, height=665, bg="white")
        self.canvas.pack()
        self.period = period
        self.previous = None
        self.panels = [(98.8, 101.2, "Расстояние от центра Эроса до аппарата, км"),
                       (21.7, 22.9, "Модуль силы притяжения Эроса, мН"),
                       (-23, 23, "Проекции силы в плоскости орбиты, мН (Fx — синяя линия, Fy — оранжевая)"),
                       (-2.2, 2.2, "Проекции скорости в плоскости орбиты, м/с (Vx — синяя линия, Vy — оранжевая)")]
        for row, (low, high, title) in enumerate(self.panels):
            top = 28 + 155 * row
            self.canvas.create_text(75, top - 14, anchor="w", text=title)
            self.canvas.create_rectangle(75, top, 650, top + 105, outline="#aaaaaa")
            for value in (low, (low + high)/2, high):
                y = top + 105 * (high - value) / (high - low)
                self.canvas.create_text(66, y, anchor="e", text=f"{value:g}".replace(".", ","))
            for fraction in (0, 0.25, 0.5, 0.75, 1):
                self.canvas.create_text(75 + 575*fraction, top + 116,
                                        text=f"{fraction * period / 3600:.1f}".replace(".", ","))
        self.canvas.create_text(360, 638, text="Время с начала моделирования, ч")

    def sample(self, seconds, radius, fx, fy, vx, vy):
        import math
        values = [radius / 1000, math.hypot(fx, fy)*1000, fx*1000, fy*1000, vx, vy]
        x = 75 + 575 * seconds / self.period
        points = []
        for index, (value, row) in enumerate(zip(values, (0, 1, 2, 2, 3, 3))):
            low, high, _ = self.panels[row]
            y = 28 + 155*row + 105 * (high - value) / (high - low)
            if self.previous:
                self.canvas.create_line(*self.previous[index], x, y,
                                        fill="#c75a12" if index in (3, 5) else "#186599", width=2)
            points.append((x, y))
        self.previous = points
        self.window.update()
