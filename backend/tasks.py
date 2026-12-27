import time


def execute_task(task_type: str, payload: dict):
    if task_type == "sum":
        return {"sum": sum(payload["numbers"])}

    elif task_type == "sort":
        return {"sorted": sorted(payload["numbers"])}

    elif task_type == "sleep":
        seconds = float(payload.get("seconds", 1))

        if not 0 <= seconds <= 60:
            raise ValueError("Invalid sleep duration")

        time.sleep(seconds)
        return {"duration": seconds}

    else:
        raise ValueError(f"Unknown task type: {task_type}")