"""Exercise the Python 3.13 native stack together, with optional GPU execution."""
import argparse
import json
import pickle
import sys

parser = argparse.ArgumentParser()
parser.add_argument("--import-order", choices=("torch-first", "tensorflow-first"), default="torch-first")
parser.add_argument("--require-cuda", action="store_true")
args = parser.parse_args()

assert sys.version_info[:2] == (3, 13), sys.version
if args.import_order == "torch-first":
    import torch
    import tensorflow as tf
else:
    import tensorflow as tf
    import torch
import numpy as np
import pys2index

torch.set_num_threads(2)
tf.config.threading.set_intra_op_parallelism_threads(2)
tf.config.threading.set_inter_op_parallelism_threads(2)
assert torch.version.cuda is not None, "The PyTorch build must retain CUDA support"

values = np.arange(9, dtype=np.float64).reshape(3, 3)
tensor = torch.from_numpy(values)
np.testing.assert_allclose((tensor @ tensor.T).numpy(), values @ values.T)
assert torch.tensor([1., 2.], requires_grad=True).square().sum().item() == 5
tf_result = tf.function(lambda x: tf.matmul(x, x, transpose_b=True))(tf.constant(values))
np.testing.assert_allclose(tf_result.numpy(), values @ values.T)

points = np.array([[0., 0.], [10., 20.], [-40., 170.]])
index = pys2index.S2PointIndex(points)
distance, position = index.query(points)
# The index stores S2 cell centres; use the upstream tests' tolerance in degrees.
np.testing.assert_allclose(distance, 0, atol=1e-6)
np.testing.assert_array_equal(points[position], points)
assert index.get_cell_ids().dtype == np.uint64
restored = pickle.loads(pickle.dumps(index))
np.testing.assert_array_equal(restored.get_cell_ids(), index.get_cell_ids())

report = {
    "python": sys.version.split()[0],
    "numpy": np.__version__,
    "pytorch": torch.__version__,
    "pytorch_cuda_build": torch.version.cuda,
    "tensorflow": tf.__version__,
    "pys2index": getattr(pys2index, "__version__", "0.1.5"),
    "import_order": args.import_order,
    "cuda_available": torch.cuda.is_available(),
    "cuda_arch_flags": torch._C._cuda_getArchFlags(),
}
if args.require_cuda:
    assert torch.cuda.is_available(), "CUDA execution is required for this run"
    gpu = torch.tensor(values, device="cuda", requires_grad=True)
    result = gpu @ gpu.T
    np.testing.assert_allclose(result.detach().cpu().numpy(), values @ values.T)
    result.sum().backward()
    assert torch.isfinite(gpu.grad).all().item()
    torch.cuda.synchronize()
    report["gpu_name"] = torch.cuda.get_device_name(0)
    report["gpu_capability"] = torch.cuda.get_device_capability(0)
    report["gpu_matmul_and_autograd"] = "passed"
    import cupy as cp
    cupy_values = cp.asarray(values)
    np.testing.assert_allclose(cp.asnumpy(cupy_values @ cupy_values.T), values @ values.T)
    cp.cuda.Stream.null.synchronize()
    report["cupy"] = cp.__version__
    report["cupy_gpu_matmul"] = "passed"

report["status"] = "passed"
print(json.dumps(report, indent=2), flush=True)
