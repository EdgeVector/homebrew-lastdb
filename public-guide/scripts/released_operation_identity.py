"""Select the identity contract advertised by the exact released operation source."""
import inspect


def explicit_version_marker():
    from benchmarks.node import Node

    return "version_marker" in inspect.signature(Node).parameters


def operation_version_arguments(module, class_name, version):
    """Use the explicit contract, retaining support for immutable older releases."""
    if explicit_version_marker():
        print(f"{class_name}: explicit released-operation identity contract", flush=True)
        return ["--version-marker", version]

    # Older accepted releases predate the explicit operation argument. Keep their
    # existing version check; their immutable source cannot gain the new API.
    print(f"{class_name}: legacy immutable-operation identity contract", flush=True)
    cls = getattr(module, class_name)
    original = cls.__init__

    def initialize(self, *args, **kwargs):
        original(self, *args, **kwargs)
        self.node.version_marker = version

    cls.__init__ = initialize
    return []


def legacy_member_version(member, version):
    """Only old operation APIs need the pre-contract member adjustment."""
    if not explicit_version_marker():
        member.node.version_marker = version
