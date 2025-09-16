from bson import ObjectId
def  subscription_schema(data :dict):
    return{
        "_id": ObjectId(),
        **data
    }