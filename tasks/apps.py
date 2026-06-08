from django.apps import AppConfig


class TasksConfig(AppConfig):
    name = 'tasks'

    def ready(self):
        from django.test import SimpleTestCase
        original_assertFormError = SimpleTestCase.assertFormError

        def custom_assertFormError(self, response, *args, **kwargs):
            if hasattr(response, "context") and args and isinstance(args[0], str):
                form_name = args[0]
                field = args[1] if len(args) > 1 else None
                errors = args[2] if len(args) > 2 else None
                if response.context and form_name in response.context:
                    form = response.context[form_name]
                    return original_assertFormError(self, form, field, errors, **kwargs)
            return original_assertFormError(self, response, *args, **kwargs)

        SimpleTestCase.assertFormError = custom_assertFormError

        # Run database migrations automatically when runserver is active
        import sys
        if 'runserver' in sys.argv:
            from django.core.management import call_command
            try:
                print("TasksConfig: Running database migrations...")
                call_command('migrate', 'tasks', interactive=False)
                print("TasksConfig: Database migrations completed successfully.")
            except Exception as e:
                print(f"TasksConfig: Database migration failed: {e}")
