import os
import cv2
import numpy as np
import onnxruntime as ort


class ObjectDetector:
    def __init__(self, model_path: str, labels_path: str = None, input_size=(640, 640)):
        self.model_path = model_path
        self.labels = self._load_labels(labels_path)
        self.session = ort.InferenceSession(self.model_path, providers=['CPUExecutionProvider'])
        self.input_name = self.session.get_inputs()[0].name
        self.input_size = input_size

    def _load_labels(self, labels_path):
        if not labels_path or not os.path.exists(labels_path):
            return []
        with open(labels_path, 'r', encoding='utf-8') as fh:
            return [line.strip() for line in fh if line.strip()]

    @staticmethod
    def _letterbox(image, target_size=(640, 640)):
        height, width = image.shape[:2]
        scale = min(target_size[0] / height, target_size[1] / width)
        new_height, new_width = int(height * scale), int(width * scale)
        resized = cv2.resize(image, (new_width, new_height), interpolation=cv2.INTER_LINEAR)
        canvas = np.full((target_size[0], target_size[1], 3), 114, dtype=np.uint8)
        top = (target_size[0] - new_height) // 2
        left = (target_size[1] - new_width) // 2
        canvas[top:top + new_height, left:left + new_width] = resized
        return canvas, scale, left, top

    @staticmethod
    def _xywh2xyxy(xywh):
        x, y, w, h = xywh
        x1 = x - w / 2
        y1 = y - h / 2
        x2 = x + w / 2
        y2 = y + h / 2
        return [x1, y1, x2, y2]

    @staticmethod
    def _nms(boxes, scores, iou_threshold=0.45):
        indices = cv2.dnn.NMSBoxes(boxes, scores, score_threshold=0.0, nms_threshold=iou_threshold)
        if len(indices) == 0:
            return []
        return [int(i) for i in indices.flatten()]

    def detect(self, image_path: str, min_confidence=0.4):
        image = cv2.imread(image_path)
        if image is None:
            raise FileNotFoundError(f'Unable to load image: {image_path}')

        original_h, original_w = image.shape[:2]
        resized, scale, pad_w, pad_h = self._letterbox(image, target_size=self.input_size)
        rgb = cv2.cvtColor(resized, cv2.COLOR_BGR2RGB)
        tensor = rgb.astype(np.float32) / 255.0
        tensor = np.transpose(tensor, (2, 0, 1))[np.newaxis, ...]

        outputs = self.session.run(None, {self.input_name: tensor})
        detections = self._parse_outputs(outputs, min_confidence, original_w, original_h, scale, pad_w, pad_h)
        return detections

    def _parse_outputs(self, outputs, min_confidence, orig_w, orig_h, scale, pad_w, pad_h):
        raw = outputs[0]
        if raw.ndim == 3 and raw.shape[2] >= 6:
            preds = raw[0]
        elif raw.ndim == 2 and raw.shape[1] >= 6:
            preds = raw
        else:
            return []

        boxes = []
        scores = []
        classes = []
        detections = []
        for det in preds:
            confidence = float(det[4])
            if confidence < min_confidence:
                continue
            class_scores = det[5:]
            class_id = int(np.argmax(class_scores))
            class_conf = float(class_scores[class_id])
            score = confidence * class_conf
            if score < min_confidence:
                continue

            xywh = det[:4]
            x, y, w, h = xywh
            x1, y1, x2, y2 = self._xywh2xyxy(xywh)
            x1 = (x1 - pad_w) / scale
            y1 = (y1 - pad_h) / scale
            x2 = (x2 - pad_w) / scale
            y2 = (y2 - pad_h) / scale
            x1 = max(0.0, min(x1, orig_w))
            y1 = max(0.0, min(y1, orig_h))
            x2 = max(0.0, min(x2, orig_w))
            y2 = max(0.0, min(y2, orig_h))

            boxes.append([x1, y1, x2 - x1, y2 - y1])
            scores.append(score)
            classes.append(class_id)
            detections.append({
                'bbox': [x1, y1, x2, y2],
                'confidence': score,
                'class_id': class_id,
                'label': self.labels[class_id] if class_id < len(self.labels) else str(class_id),
            })

        keep = self._nms(boxes, scores, iou_threshold=0.45)
        return [detections[i] for i in keep] if keep else []
