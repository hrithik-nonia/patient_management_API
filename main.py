from fastapi import FastAPI, Path, Query, HTTPException, status
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field, computed_field
from typing import Annotated, Literal, Optional
import json

app = FastAPI()


# load patient data from DB
def load_data():
    with open("patients.json", "r") as p:
        data = json.load(p)

    return data


# save data into DB
def save_data(data):
    with open("patients.json", "w") as p:
        json.dump(data, p)


# retrive method -> GET
@app.get("/")
def hello():
    return {"message": "patient management system api"}


@app.get("/about")
def about():
    return {"message": "we manages patients data"}


@app.get("/view_patients")
def view():
    data = load_data()

    return data


@app.get("/patient/{patient_id}")
def patient(
    patient_id: str = Path(
        ..., description="id of the patient in the db", example="P001"
    )
):
    # first load all the patients
    data = load_data()

    if patient_id in data:
        return data[patient_id]
    raise HTTPException(status_code=404, detail="patient not found")


@app.get("/sort")
def sort_patient(
    sort_by: str = Query(..., description="sort on the bases of height , weight , bmi"),
    order: str = Query("asc", description="sort in asc or desc order"),
):
    valid_fields = ["height", "weight", "bmi"]

    if sort_by not in valid_fields:
        raise HTTPException(
            status_code=400, detail=f"Invalid field select from {valid_fields}"
        )
    if order not in ["asc", "desc"]:
        raise HTTPException(
            status_code=400, detail="Invalid order select from asc and desc"
        )

    data = load_data()
    sort_order = True if order == "desc" else False
    sorted_data = sorted(
        data.values(), key=lambda x: x.get(sort_by, 0), reverse=sort_order
    )

    return sorted_data


# create pydantic model for data validation to save data into DB
class Patient(BaseModel):
    # required fields for patients data
    id: Annotated[str, Field(..., description="id of the patient", examples=["P001"])]

    name: Annotated[
        str,
        Field(
            ..., description="name of the patient", examples=["hritik"], max_length=50
        ),
    ]

    city: Annotated[
        str,
        Field(
            ...,
            description="city where the patient is living",
            examples=["grugram"],
            max_length=100,
        ),
    ]

    age: Annotated[
        int, Field(..., description="Age of the patient", examples=["17"], gt=0, lt=120)
    ]

    gender: Annotated[
        Literal["Male", "Female", "Others"],
        Field(..., description="gender of the patient"),
    ]

    height: Annotated[
        float,
        Field(..., gt=0, description="Height of the patient in fit", examples=["6.5"]),
    ]
    weight: Annotated[
        float, Field(..., description="Weight of the patient in kg", gt=0)
    ]

    @computed_field
    @property
    def bmi(self) -> float:
        height_in_meters = self.height * 0.3048  # feet → meters
        bmi = round(self.weight / (height_in_meters**2), 2)
        return bmi

    @computed_field
    @property
    def verdict(self) -> str:
        if self.bmi < 18.5:
            return "Under weight"
        elif 18.5 <= self.bmi < 25:
            return "Normal"
        elif 25 <= self.bmi < 30:
            return "Over weight"
        else:
            return "Obses"


# create method -> POST
@app.post("/create")
def create_patient(patient: Patient):

    # load existing patient data
    data = load_data()

    # check patient already exist karta hai ki nahi with the help of patient id
    if patient.id in data:
        raise HTTPException(
            status_code=409, detail="Patient with this ID already exists"
        )

    # if patient is not exist in DB we will create a new patient
    else:
        data[patient.id] = patient.model_dump(
            exclude=["id"]
        )  # patient object ko python dictonary me convert kiya, id ko nikal ke patient data ka key banaya

    # save into the JSON file
    save_data(data)

    # send response back to the client
    return JSONResponse(
        status_code=201, content={"message": "patient created successfully"}
    )


# create a pydantic model to update existing data in DB
class PatientUpdate(BaseModel):
    name: Annotated[
        Optional[str],
        Field(
            default=None,
            description="name of the patient",
            examples=["hritik"],
            max_length=50,
        ),
    ]

    city: Annotated[
        Optional[str],
        Field(
            default=None,
            description="city where the patient is living",
            examples=["grugram"],
            max_length=100,
        ),
    ]

    age: Annotated[
        Optional[int],
        Field(
            default=None,
            description="Age of the patient",
            examples=["17"],
            gt=0,
            lt=120,
        ),
    ]

    gender: Annotated[
        Optional[Literal["Male", "Female", "Others"]],
        Field(default=None, description="gender of the patient"),
    ]

    height: Annotated[
        Optional[float],
        Field(
            default=None,
            gt=0,
            description="Height of the patient in fit",
            examples=["6.5"],
        ),
    ]
    weight: Annotated[
        Optional[float],
        Field(default=None, description="Weight of the patient in kg", gt=0),
    ]


# Update method -> PUT / PATCH
@app.put("/update/{patient_id}", status_code=200)
def update_patient(patient_id: str, patient_update: PatientUpdate):
    # load existing data
    data = load_data()

    # check patient_id is in DB or Not
    if patient_id not in data:  # if id is not in DB
        raise HTTPException(
            status_code=404, detail=f"patient with {patient_id} id is not found"
        )
    else:  # if id is in DB
        existing_patient_info = data[patient_id]

        # convert patient_update pydantic object into dictonary
        updated_patient_info = patient_update.model_dump(exclude_unset=True)

        for (
            key,
            value,
        ) in updated_patient_info.items():  # type() key value ko tuple me deta hai
            existing_patient_info[key] = value

    # patient ka updated data dict ko hm pydantic object me convert karenge -> updated data se pydantic model me bmi aur verdict calculate hoga -> ab sab updated vale mil giya including bmi and verdict ab ise phir se dict me convert karenge aur database ma save kardenga
    existing_patient_info["id"] = (
        patient_id  # Patient pydantic model ke require field me id hai isliya id diya
    )
    patient_pydantic_obj = Patient(**existing_patient_info)  # convert pydantic obj

    existing_patient_info = patient_pydantic_obj.model_dump(
        exclude=["id"]
    )  # pydantic obj ko dict me convert kiya , id hataya q ki id DB me hai

    data[patient_id] = existing_patient_info  # updated patient data

    # save patient data
    save_data(data)

    # successfull hone per response send kiya

    return {"message": "Patient updated successfully"}


# delete method -> DELETE
@app.delete("/delete/{patient_id}")
def delete_patient(patient_id: str):

    # load data first
    data = load_data()

    # check patient id existe karta hai ya nahi
    if patient_id not in data:
        raise HTTPException(status_code=404, detail="patient not found")

    del data[patient_id]  # delete patient kiya provided id ke help se

    save_data(data)  # data save kiya DB me

    return JSONResponse(status_code=200, content={"message": "patient deleted"})
