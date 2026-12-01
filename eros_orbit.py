import math
import time
import krpc
from krpc.ksp.spacecenter import CameraMode
from krpc.services.stdlib import ColorRGB
from orbit_graphs import OrbitGraphs

mu = 446_300       # графитационный праметр Эроса, м^3/с^2 (NASA PDS)
mass = 500         # приблизительная массса аппарата при орбитальном движении.
periapsis = 99_000 # минамальная орбитальная высота, м
apoapsis = 101_000 # максимальная орбитальная высота, м
a = (periapsis + apoapsis) / 2 # большая полуось, м
period = math.tau * math.sqrt(a**3 / mu) # период обращения, с


def gravity(x, y):
    r = math.hypot(x, y)
    return -mu*x/r**3, -mu*y/r**3  # ускорение апаарата к Эрос, м/с^2


def step(x, y, vx, vy, dt):
    # Второй закон Ньютона. Прменяем половину ускорения на каждой итерации.
    ax, ay = gravity(x, y)
    vx += ax * dt/2
    vy += ay * dt/2
    x += vx * dt
    y += vy * dt
    ax, ay = gravity(x, y)
    return x, y, vx + ax * dt/2, vy + ay * dt/2


def display_vector(x, y, side):
    # Periapsis is along the two vessels' starting separation (along-track).
    tilt = math.radians(59)
    return (y * math.cos(tilt), side * x, y * math.sin(tilt))


def playback(seconds):
    # Плавный старт и остановка модели за 60 игровых секунд.
    if seconds <= 0:
        return 0, 0, 0
    if seconds >= 60:
        return period, 0, 0
    t = seconds / 60
    return (period * t**2 * (3 - 2*t),
            period * 6*t*(1-t) / 60,
            period * (6 - 12*t) / 60**2)


def run():
    #Отрисовка орбитиы внутри KSP.
    conn = krpc.connect(name="NEAR orbit physics")
    try:
        # Получаем ссылки на объекты в игре.
        space = conn.space_center
        vessels = {v.name: v for v in space.vessels}
        rock = vessels.get("433 Eros")
        probe = vessels.get("NEAR Shoemaker")
        if rock is None or probe is None:
            raise SystemExit("Обновите сценарий.")
        if space.active_vessel != rock:
            space.active_vessel = rock
        frame = rock.orbital_reference_frame
        # Установка камеры
        space.camera.mode = CameraMode.free
        space.camera.distance = min(space.camera.max_distance, 90)
        draw = conn.drawing
        marker = draw.add_sphere((0, 0, 0), 1.2, frame)
        marker.color = ColorRGB(1, 0.45, 0.08)
        if probe.packed:
            raise SystemExit("Физика остановлена.")
        side = math.copysign(1, probe.position(frame)[1])
        x, y = periapsis, 0
        vx, vy = 0, math.sqrt(mu * (2/periapsis - 1/a)) 
        # 100 км в расчёте соответствуют 25 м в сцене.
        display_scale = 25 / a
        craft_mass = probe.mass
        force = conn.debug.add_force(probe.parts.root, (0, 0, 0), probe.position(frame), frame)
        graphs = OrbitGraphs(period)
        closed = False
        def close():
            nonlocal closed
            closed = True
            graphs.window.destroy()
        graphs.window.protocol("WM_DELETE_WINDOW", close)
        trail = []
        path = None
        elapsed = 0
        start = None
        setup_time = space.ut
        opposite_reached = False
        finished = False
        while not closed:
            now = space.ut
            target, rate, rate_change = playback(now - start if start is not None else 0)
            while elapsed < target:
                dt = min(10, target - elapsed)
                x, y, vx, vy = step(x, y, vx, vy, dt)
                elapsed += dt
            location = display_vector(display_scale*x, display_scale*y, side)
            if space.active_vessel != rock or probe.packed:
                raise SystemExit("The active vessel changed. Stopping the demonstration.")
            actual = probe.position(frame)
            speed = probe.velocity(frame)
            if start is None and math.dist(actual, location) <= 0.10 and math.hypot(*speed) <= 0.10:
                start = now
                trail.append(actual)
            elif start is None and now - setup_time > 25:
                raise SystemExit(f"Аппарат не занял стартовую позицию. Осталось {math.dist(actual, location):.2f} м.")
            if elapsed >= period:
                # Возвращаем аппарат к первой измеренной точке следа.
                location = trail[0]
            ax, ay = gravity(x, y)
            wanted_speed = display_vector(vx*display_scale*rate, vy*display_scale*rate, side)
            acceleration = display_vector(display_scale*(ax*rate**2 + vx*rate_change),
                                          display_scale*(ay*rate**2 + vy*rate_change), side)
            # Сила в векторном представлении
            force.position = actual
            force.force_vector = tuple(craft_mass * (acceleration[i]
                + 2*(location[i] - actual[i]) + 3*(wanted_speed[i] - speed[i]))
                for i in range(3))
            # Нос корабля остается направлен в сторону астероида
            inward = tuple(-component for component in actual)
            conn.debug.set_direction(inward, float("nan"), frame, probe)
            # Отрисовка орбиты в KSP
            if start is not None and side*actual[1] < -20:
                opposite_reached = True
            if trail and not finished and math.dist(actual, trail[-1]) > 1500 * display_scale:
                trail.append(actual)
                if path is None:
                    path = draw.add_polyline(trail, frame)
                else:
                    path.vertices = trail
            if finished or start is None:
                graphs.window.update()
            else:
                graphs.sample(elapsed, math.hypot(x, y), mass*ax, mass*ay, vx, vy)
            if elapsed >= period and not closed and not finished:
                gap = math.dist(actual, trail[0])
                if opposite_reached and path is not None and gap <= 0.15 and math.hypot(*speed) <= 0.15:
                    path.vertices = trail + [actual, trail[0]]
                    print(f"Расстояние до начала следа при замыкании: {gap:.3f} м")
                    graphs.window.title("Виток завершён — закройте окно графиков")
                    finished = True
                elif now - start > 75:
                    raise SystemExit(f"Виток не подтверждён. До первой точки следа {gap:.2f} м.")
            time.sleep(0.05)
    finally:
        conn.close()


if __name__ == "__main__":
    run()
