"""Write mms_graph.onnx: the wav2vec2 CTC network as a small ONNX graph with no weights inside.

Every weight points into the original model.safetensors by byte offset, so the app only has to
download the untouched Hugging Face file. The graph must sit in the same folder as that file.

Usage: python make_graph.py <model.safetensors> <out.onnx>
"""
import json
import struct
import sys

import numpy as np
import onnx
from onnx import TensorProto as T
from onnx import helper as h
from onnx import numpy_helper

src, out = sys.argv[1:3]
with open(src, "rb") as f:
    n = struct.unpack("<Q", f.read(8))[0]
    head = json.loads(f.read(n))
base = 8 + n

nodes, inits, used = [], [], set()
count = 0


def W(name):
    """A weight stored in model.safetensors."""
    if name not in used:
        used.add(name)
        e = head[name]
        t = T()
        t.name, t.data_type = name, T.FLOAT
        t.dims.extend(e["shape"])
        t.data_location = T.EXTERNAL
        a, b = e["data_offsets"]
        for k, v in (("location", "model.safetensors"), ("offset", base + a), ("length", b - a)):
            x = t.external_data.add()
            x.key, x.value = k, str(v)
        inits.append(t)
    return name


def C(name, value):
    if name not in used:
        used.add(name)
        inits.append(numpy_helper.from_array(np.array(value), name))
    return name


def op(kind, *inp, domain="", **attr):
    global count
    count += 1
    o = f"{kind}_{count}"
    nodes.append(h.make_node(kind, list(inp), [o], name=o, domain=domain, **attr))
    return o


def gelu(x):
    return op("Gelu", x, domain="com.microsoft")


def norm(x, p):
    return op("LayerNormalization", x, W(p + ".weight"), W(p + ".bias"), axis=-1, epsilon=1e-5)


def linear(x, p):
    return op("Add", op("MatMul", x, op("Transpose", W(p + ".weight"), perm=[1, 0])), W(p + ".bias"))


P = "wav2vec2."
x = op("Unsqueeze", "wave", C("ax1", np.int64([1])))
for i, (k, s) in enumerate(zip((10, 3, 3, 3, 3, 2, 2), (5, 2, 2, 2, 2, 2, 2))):
    q = f"{P}feature_extractor.conv_layers.{i}"
    inp = [x, W(q + ".conv.weight")] + ([W(q + ".conv.bias")] if q + ".conv.bias" in head else [])
    x = op("Conv", *inp, kernel_shape=[k], strides=[s])
    x = gelu(op("Transpose", norm(op("Transpose", x, perm=[0, 2, 1]), q + ".layer_norm"), perm=[0, 2, 1]))
x = op("Transpose", x, perm=[0, 2, 1])
x = linear(norm(x, P + "feature_projection.layer_norm"), P + "feature_projection.projection")

# positional convolution with weight normalisation over the kernel axis
q = P + "encoder.pos_conv_embed.conv"
v = W(q + ".parametrizations.weight.original1")
size = op("ReduceL2", v, C("ax01", np.int64([0, 1])), keepdims=1)
w = op("Mul", v, op("Div", W(q + ".parametrizations.weight.original0"), size))
y = op("Conv", op("Transpose", x, perm=[0, 2, 1]), w, W(q + ".bias"), kernel_shape=[128], pads=[64, 63], group=16)
x = op("Add", x, op("Transpose", gelu(y), perm=[0, 2, 1]))

split, join = C("split", np.int64([0, 0, 16, 64])), C("join", np.int64([0, 0, 1024]))
scale = C("scale", np.float32(1 / 8.0))
for i in range(24):
    q = f"{P}encoder.layers.{i}"
    y = norm(x, q + ".layer_norm")
    a, b, c = (
        op("Transpose", op("Reshape", linear(y, f"{q}.attention.{k}_proj"), split), perm=p)
        for k, p in (("q", [0, 2, 1, 3]), ("k", [0, 2, 3, 1]), ("v", [0, 2, 1, 3]))
    )
    y = op("MatMul", op("Softmax", op("MatMul", op("Mul", a, scale), b), axis=-1), c)
    y = op("Reshape", op("Transpose", y, perm=[0, 2, 1, 3]), join)
    x = op("Add", x, linear(y, q + ".attention.out_proj"))
    y = gelu(linear(norm(x, q + ".final_layer_norm"), q + ".feed_forward.intermediate_dense"))
    x = op("Add", x, linear(y, q + ".feed_forward.output_dense"))
x = linear(norm(x, P + "encoder.layer_norm"), "lm_head")
nodes.append(h.make_node("LogSoftmax", [x], ["logp"], name="logp", axis=-1))

left = set(head) - used - {"__metadata__"}
print("weights used", len(used & set(head)), "not used", sorted(left))
g = h.make_graph(
    nodes, "mms",
    [h.make_tensor_value_info("wave", T.FLOAT, ["b", "n"])],
    [h.make_tensor_value_info("logp", T.FLOAT, ["b", "t", 31])], inits,
)
m = h.make_model(g, opset_imports=[h.make_opsetid("", 18), h.make_opsetid("com.microsoft", 1)])
m.ir_version = 9
onnx.save(m, out)
