"""Minimal protobuf view of the exact pinned YuNet graph, not a general ONNX loader.

Field numbers follow https://github.com/onnx/onnx/blob/main/onnx/onnx.proto.
No external tensor files, operators, Python code or arbitrary model hashes run.
Uses the already installed protobuf package; no ONNX runtime installation.
"""

from google.protobuf import descriptor_pb2, descriptor_pool, message_factory


def graph_message(data):
    schema = descriptor_pb2.FileDescriptorProto(name="np_yunet.proto", package="np_yunet")

    def message(name, fields):
        item = schema.message_type.add(name=name)
        for name, number, kind, repeated, ref in fields:
            field = item.field.add(name=name, number=number, type=kind, label=3 if repeated else 1)
            if ref:
                field.type_name = ".np_yunet." + ref

    message(
        "Tensor",
        [
            ("dims", 1, 3, True, None),
            ("data_type", 2, 5, False, None),
            ("float_data", 4, 2, True, None),
            ("int64_data", 7, 3, True, None),
            ("name", 8, 9, False, None),
            ("raw_data", 9, 12, False, None),
        ],
    )
    message(
        "Attribute",
        [
            ("name", 1, 9, False, None),
            ("f", 2, 2, False, None),
            ("i", 3, 3, False, None),
            ("s", 4, 12, False, None),
            ("t", 5, 11, False, "Tensor"),
            ("floats", 7, 2, True, None),
            ("ints", 8, 3, True, None),
        ],
    )
    message(
        "Node",
        [
            ("input", 1, 9, True, None),
            ("output", 2, 9, True, None),
            ("op_type", 4, 9, False, None),
            ("attribute", 5, 11, True, "Attribute"),
        ],
    )
    message("Value", [("name", 1, 9, False, None)])
    message(
        "Graph",
        [
            ("node", 1, 11, True, "Node"),
            ("initializer", 5, 11, True, "Tensor"),
            ("input", 11, 11, True, "Value"),
            ("output", 12, 11, True, "Value"),
        ],
    )
    message("Model", [("graph", 7, 11, False, "Graph")])
    pool = descriptor_pool.DescriptorPool()
    pool.Add(schema)
    model = message_factory.GetMessageClass(pool.FindMessageTypeByName("np_yunet.Model"))()
    model.ParseFromString(data)
    return model.graph
