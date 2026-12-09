"""One closed tool surface for the Web UI and host-owned MCP registration."""


class PublisherAPI:
    def __init__(self, publisher, assistant, runtime):
        self.publisher = publisher
        self.assistant = assistant
        self.runtime = runtime
        self.methods = {
            "publisher.snapshot": self.snapshot,
            "publisher.start": self.start,
            "publisher.stop": self.stop,
            "publisher.reset": self.reset,
            "publisher.set_plugin": self.set_plugin,
            "publisher.set_instance": self.set_instance,
            "publisher.repair": self.repair,
            "assistant.analyse": self.analyse,
            "assistant.apply": self.apply,
        }

    def bind(self, view):
        for name, method in self.methods.items():
            view.bind_call(name, method)

    def unbind(self, view):
        for name, method in self.methods.items():
            view.unbind_call(name, method)

    @staticmethod
    def _id(value):
        if not isinstance(value, str) or not 1 <= len(value) <= 200:
            raise ValueError("Expected a nonempty identifier of at most 200 characters")
        return value

    def snapshot(self):
        def read():
            return {**self.publisher.snapshot(), "assistant": self.assistant.snapshot()}

        return self.runtime.call(read)

    def start(self, mode="validate"):
        self.runtime.call(self.publisher.start, mode)
        return self.snapshot()

    def stop(self):
        self.runtime.call(self.publisher.stop)
        return self.snapshot()

    def reset(self):
        self.runtime.call(self.publisher.reset)
        return self.snapshot()

    def set_plugin(self, plugin_id, enabled):
        if type(enabled) is not bool:
            raise ValueError("enabled must be boolean")
        self.runtime.call(self.publisher.set_plugin, self._id(plugin_id), enabled)
        return self.snapshot()

    def set_instance(self, instance_id, enabled):
        if type(enabled) is not bool:
            raise ValueError("enabled must be boolean")
        self.runtime.call(self.publisher.set_instance, self._id(instance_id), enabled)
        return self.snapshot()

    def repair(self, plugin_id, action_id):
        return self.runtime.call(self.publisher.repair, self._id(plugin_id), self._id(action_id))

    def analyse(self, plugin_id, automatic=False):
        if type(automatic) is not bool:
            raise ValueError("automatic must be boolean")
        return self.runtime.call(self.assistant.analyse, self._id(plugin_id), automatic)

    def apply(self, plan_id):
        return self.runtime.call(self.assistant.apply, self._id(plan_id))
