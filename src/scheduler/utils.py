import datetime as dt


def sanitize_trigger_kwargs(trigger_kwargs: dict) -> dict:
    sanitized_trigger_kwargs = {
        "trigger": trigger_kwargs.get("trigger"),
    }
    if trigger_kwargs["trigger"] == "cron":
        for key in ("month", "day", "hour", "minute", "second"):
            if key in trigger_kwargs:
                sanitized_trigger_kwargs[key] = trigger_kwargs[key]
    elif trigger_kwargs["trigger"] == "date":
        if "run_date" in trigger_kwargs:
            sanitized_trigger_kwargs["run_date"] = trigger_kwargs["run_date"]
        else:
            raise ValueError("run_date is required for date trigger")
    elif trigger_kwargs["trigger"] == "interval":
        # scheduling at a specific time is achieved with a
        # day-long interval, starting at a specific datetime
        sanitized_trigger_kwargs["days"] = 1
        # set start date
        now = dt.datetime.now()
        year, month, day = now.year, now.month, now.day
        time_str = trigger_kwargs["interval"]
        hour, minute = [int(t) for t in time_str.split(":")]
        start_date = dt.datetime(year, month, day, hour, minute)
        if start_date < now:
            start_date += dt.timedelta(days=1)
        sanitized_trigger_kwargs["start_date"] = start_date
    return sanitized_trigger_kwargs


def prepare_trigger_kwargs(trigger_kwargs: dict) -> dict:
    if trigger_kwargs["trigger"] == "date":
        return trigger_kwargs | {
            "run_date": dt.datetime.strptime(
                trigger_kwargs.get("run_date"), "%Y-%m-%d %H:%M:%S"
            ),
        }
    return trigger_kwargs
