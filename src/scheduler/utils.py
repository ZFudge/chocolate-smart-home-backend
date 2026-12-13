import datetime as dt


def sanitize_scheduler_kwargs(scheduler_kwargs: dict) -> dict:
    sanitized_scheduler_kwargs = {
        "trigger": scheduler_kwargs.get("trigger"),
    }
    if scheduler_kwargs["trigger"] == "cron":
        for key in ("month", "day", "hour", "minute", "second"):
            if key in scheduler_kwargs:
                sanitized_scheduler_kwargs[key] = scheduler_kwargs[key]
    elif scheduler_kwargs["trigger"] == "date":
        if "run_date" in scheduler_kwargs:
            sanitized_scheduler_kwargs["run_date"] = scheduler_kwargs["run_date"]
        else:
            raise ValueError("run_date is required for date trigger")
    elif scheduler_kwargs["trigger"] == "interval":
        # scheduling at a specific time is achieved with a
        # day-long interval, starting at a specific datetime
        sanitized_scheduler_kwargs["days"] = 1
        # set start date
        now = dt.datetime.now()
        year, month, day = now.year, now.month, now.day
        time_str = scheduler_kwargs["interval"]
        hour, minute = [int(t) for t in time_str.split(":")]
        start_date = dt.datetime(year, month, day, hour, minute)
        if start_date < now:
            start_date += dt.timedelta(days=1)
        sanitized_scheduler_kwargs["start_date"] = start_date
    return sanitized_scheduler_kwargs


def prepare_scheduler_kwargs(scheduler_kwargs: dict) -> dict:
    if scheduler_kwargs["trigger"] == "date":
        return scheduler_kwargs | {
            "run_date": dt.datetime.strptime(
                scheduler_kwargs.get("run_date"), "%Y-%m-%d %H:%M:%S"
            ),
        }
    return scheduler_kwargs
