from backend.app.tasks.test_tasks import ping_task, system_health_task


def test_ping_task_execution():
    result = ping_task(3, 4)
    assert result["status"] == "success"
    assert result["result"] == 7
    assert "Celery worker is responsive" in result["message"]


def test_system_health_task_execution():
    result = system_health_task()
    assert result["status"] == "healthy"
    assert "worker" in result
    assert result["timestamp"] > 0
