"""
This module connects to a MongoDB database to insert and retrieve muscle ultrasound dataset metadata.
It uses Streamlit secrets for secure connection management.

Note
----
It is only possible to insert data into the database with access rights to the MongoDB atlas.
"""

import streamlit as st
from pymongo import MongoClient

MONGO_URI = st.secrets.mongo["CONNECTION_STRING"]

# Connect to MongoDB
client = MongoClient(MONGO_URI)

# Select the database and collection
db = client.muscle_ultrasound
collection = db.datasets

# Example data
dictionary = [
    {
        "DATASET_NAME": "MultiBiomechTissue_2026",
        "DOI": "10.6084/m9.figshare.31030252",
        "VERSION": "1.0",
        "MUSCLE": [
            "Triceps Brachii",
            "Brachialis"
        ],
        "MUSCLE_REGION": [
            "Middle"
        ],
        "DEVICE": [],
        "TRANSDUCER": None,
        "DATA_TYPE": "Video",
        "FILE_TYPE": [
            "mp4"
        ],
        "IMAGE_TYPE": [],
        "IMAGE_NUMBER": 300000,
        "VIDEO_NUMBER": 36,
        "DATA_PLANE": [
            "Transverse"
        ],
        "SCANNING_FREQUENCY": None,
        "SAMPLING_RATE": 60,
        "PARTICIPANT_AGE": 27,
        "PARTICIPANT_HEIGHT": None,
        "PARTICIPANT_BODYMASS": None,
        "PARTICIPANT_SEX": "Both",
        "SAMPLE_SIZE": 36,
        "DATA_LABELS": True,
        "DATA_LABELS_DESCRIPTION": "The DUSTrack workflow28 was used to obtain point trajectories over time in pixel coordinates (Fig. 1e). No transformation was performed to register ultrasound image coordinates to the laboratory (motion capture) reference frame. For each participant, 20\u201330 frames were manually annotated using a custom graphical user interface designed to promote temporally coherent labeling. Initial labels were augmented using the LK-RSTC algorithm46 to generate training data. A DeepLabCut model (ResNet-50 architecture) was trained for 500,000 iterations, and the best snapshot (lowest test error) was used for inference. Model outputs were visually inspected and refined with additional labeled frames if necessary. To reduce frame-to-frame noise from the ResNet outputs, an LK-RSTC based post-processing filter28 was used.",
        "SHORT_DESCRIPTION": "he dataset includes processed signals, derived parameters (segmented reach events, tissue boundary motion, arm kinematics, tremor events, and muscle activation levels), and metadata. Notably, using the DUSTrack point-tracking workflow, we provide trajectories for 11 points across approximately 300,000 ultrasound frames from the upper arm. This resource enables at least three primary applications: (1) supervised training and benchmarking of deep learning models for point tracking in ultrasound videos, (2) development of ultrasound-based metrics for characterizing soft tissue mechanics, and (3) biomechanical investigation of how tissue-level dynamics support motor performance. All data, processing code, and tutorials are provided in accessible formats with documentation.",
        "DATASET_YEAR": "2026",
        "PUBLICATION_LINK": "https://www.nature.com/articles/s41597-026-07019-3",
        "DATASET_LINK": "https://doi.org/10.6084/m9.figshare.31030252",
        "AUTHORS": [
            "Roger Pallar\u00e8s-L\u00f3pez",
            "Duarte Folgado",
            "Uriel Magana-Salgado",
            "Jessica Rosendorf",
            "Enya Ryu",
            "Micha Feigin-Almon",
            "Hugo Gamboa",
            "Luca Daniel",
            "Brian W. Anthony & Praneeth Namburi"
        ],
        "CONTACT": "praneeth@mit.edu",
        "LICENSE": "Creative Commons Attribution 4.0 International (CC BY 4.0)"
    }
]


# Insert data into the collection
# Uncomment the next line to insert template data into database
# collection.insert_many(dictionary)

# Retrieve and print data from the collection
query = {"DATASET_NAME": "MultiBiomechTissue_2026"}
results = collection.find(query)

# Print the result, DATASET_LINK must be present
print([result["DATASET_LINK"] for result in results])
