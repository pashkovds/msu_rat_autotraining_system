FROM ultralytics/ultralytics:latest

workdir /builds
RUN git clone https://github.com/openai/CLIP.git && cd CLIP && pip install .


WORKDIR /app
RUN wget https://github.com/ultralytics/assets/releases/download/v8.3.0/yolov8m-world.pt

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

RUN apt-get update && apt-get install -y libgtk2.0-dev pkg-config
RUN pip uninstall opencv-python; pip install opencv-python

COPY ./app ./app

